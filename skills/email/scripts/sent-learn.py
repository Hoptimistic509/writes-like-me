#!/usr/bin/env python3
"""Learn the operator's voice from what he actually sent.

Every staged /email draft is recorded (signed-draft.py does it automatically; other lanes call
`record`). When the operator says "sent", this finds the real sent message in Gmail, cuts the
signature and any quoted thread, diffs it line by line against the staged draft, and saves the
pair privately so the model can turn the edits into rules in references/voice-lessons.md.

  sent-learn.py                      # check every pending draft, report what he changed
  sent-learn.py --subject "To-do"    # only pending drafts whose subject contains this
  sent-learn.py list                 # pending drafts, oldest first
  sent-learn.py record --to a@x.com --subject "..." --body-file body.txt [--mailbox partner]
                       [--draft-id ID] [--cc c@z.com]

Pairs land in $EMAIL_VOICE_DIR (default $PRIVATE_NOTES/voice/email, PRIVATE_NOTES defaults to
~/private-notes), never in the knowledge base ($KNOWLEDGE_BASE, default ~/knowledge-base):
they hold client names and numbers. Read-only against Gmail. Never sends.
"""
import argparse
import difflib
import html as htmllib
import importlib.util
import json
import os
import re
import sys
import time
import urllib.parse
from datetime import datetime, timezone

KNOWLEDGE_BASE = os.path.expanduser(os.environ.get("KNOWLEDGE_BASE", "~/knowledge-base"))
PRIVATE_NOTES = os.path.expanduser(os.environ.get("PRIVATE_NOTES", "~/private-notes"))
BK = os.path.join(KNOWLEDGE_BASE, "tools/mail/mail.py")
ROOT = os.path.expanduser(os.environ.get("EMAIL_VOICE_DIR", os.path.join(PRIVATE_NOTES, "voice/email")))
PENDING, PAIRS, DONE = (os.path.join(ROOT, d) for d in ("pending", "pairs", "resolved"))
EXPIRE_DAYS = 14


def load_bk():
    spec = importlib.util.spec_from_file_location("bkmail", BK)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:48] or "email"


def norm_subject(s):
    s = re.sub(r"^\s*((re|fwd?|fw)\s*:\s*)+", "", s or "", flags=re.I)
    return re.sub(r"\s+", " ", s).strip().lower()


QUOTES = str.maketrans({chr(0x2018): "'", chr(0x2019): "'", chr(0x201C): '"', chr(0x201D): '"', chr(0xA0): " "})


# Gmail's composer rebuilds the plain part from the HTML on send, so a staged "• item" or "1. item" comes back
# as "- item" even when the real <ul>/<ol> is unchanged (2026-12-07, a call-recap email: every list line showed as
# CHANGED and the score read 97% with no list edits). Compare list items without their marker.
LIST_MARK = re.compile(r"^(?:[•\-*]|\d+[.)/])\s+")


def lines_of(text):
    """Comparable lines: entities decoded, curly quotes straightened, whitespace collapsed, list markers dropped."""
    text = htmllib.unescape(text).translate(QUOTES).replace("\r", "")
    return [LIST_MARK.sub("", re.sub(r"\s+", " ", ln).strip()) for ln in text.splitlines() if ln.strip()]


# --- recording ------------------------------------------------------------
def record(to, subject, body, mailbox="cody", cc=None, draft_id=None, message_id=None, thread_id=None):
    """Save what was staged. Called by signed-draft.py; safe to call again on --update."""
    os.makedirs(PENDING, exist_ok=True)
    now = time.time()
    key = draft_id or f"{int(now)}-{slug(subject)}"
    path = os.path.join(PENDING, re.sub(r"[^A-Za-z0-9_.-]", "_", key) + ".json")
    rec = {
        "mailbox": mailbox, "to": list(to), "cc": list(cc or []), "subject": subject, "body": body,
        "draft_id": draft_id, "message_id": message_id, "thread_id": thread_id,
        "staged_at": now, "staged_at_iso": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    if os.path.exists(path):  # a revision keeps the first staging time so the sent search window holds
        old = json.load(open(path))
        rec["staged_at"], rec["staged_at_iso"] = old["staged_at"], old["staged_at_iso"]
        rec["revisions"] = old.get("revisions", 0) + 1
    with open(path, "w") as f:
        json.dump(rec, f, indent=2)
    os.chmod(path, 0o600)
    return path


def pending(subject_filter=None):
    if not os.path.isdir(PENDING):
        return []
    out = []
    for name in sorted(os.listdir(PENDING)):
        if name.endswith(".json"):
            p = os.path.join(PENDING, name)
            rec = json.load(open(p))
            if subject_filter and subject_filter.lower() not in rec["subject"].lower():
                continue
            out.append((p, rec))
    return sorted(out, key=lambda x: x[1]["staged_at"])


def retire(path, rec, status, extra=None):
    os.makedirs(DONE, exist_ok=True)
    rec = dict(rec, status=status, resolved_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
               **(extra or {}))
    dest = os.path.join(DONE, os.path.basename(path))
    with open(dest, "w") as f:
        json.dump(rec, f, indent=2)
    os.chmod(dest, 0o600)
    os.remove(path)


# --- reading the sent message -------------------------------------------------
CUT_MARKERS = re.compile(r'<(div|blockquote)[^>]*class="[^"]*gmail_(signature|quote)', re.I)


def _find_part(payload, mime):
    if payload.get("mimeType") == mime and payload.get("body", {}).get("data"):
        return payload["body"]["data"]
    for p in payload.get("parts", []) or []:
        hit = _find_part(p, mime)
        if hit:
            return hit
    return None


def sent_body(bk, msg, sig_text):
    """The words he wrote: HTML part cut before Gmail's signature/quote blocks, then a line-level
    fallback for the signature and an 'On ... wrote:' cut for replies."""
    html = _find_part(msg.get("payload", {}), "text/html")
    if html:
        raw = bk._b64(html)
        m = CUT_MARKERS.search(raw)
        text = bk.html_to_text(raw[:m.start()] if m else raw)
    else:
        text = bk._body_text(msg.get("payload", {}))
    ls = lines_of(text)
    for i, ln in enumerate(ls):  # quoted thread
        if re.match(r"^On .{5,300}wrote:$", ln) or (ln.startswith("On ") and i + 1 < len(ls) and ls[i + 1] == "wrote:") \
                or ln.startswith("---------- Forwarded message"):
            ls = ls[:i]
            break
    sig = lines_of(sig_text)
    if sig:  # signature that survived as plain lines
        for i in range(len(ls) - 1, -1, -1):
            if ls[i] == sig[0] and (len(sig) < 2 or ls[i + 1:i + 2] == sig[1:2]):
                ls = ls[:i]
                break
    while ls and ls[-1] in ("--", "-- "):
        ls.pop()
    return ls


def find_sent(bk, tok, rec):
    after = int(rec["staged_at"]) - 120
    q = f"in:sent to:{rec['to'][0]} after:{after}"
    res = bk.gmail("GET", "messages?" + urllib.parse.urlencode({"q": q, "maxResults": 10}), tok)
    best, best_score = None, 0.0
    staged = "\n".join(lines_of(rec["body"]))
    for ref in res.get("messages", []) or []:
        m = bk.gmail("GET", f"messages/{ref['id']}?format=full", tok)
        # A message sent before the draft existed can't be his edit of it. On 2026-12-03 he wrote his own
        # team reply 68 s before the draft was staged and deleted the draft. The 120 s query slack paired
        # them anyway, as a "kept 5%" edit. Allow 10 s of clock skew, no more.
        if int(m.get("internalDate", "0")) / 1000 < rec["staged_at"] - 10:
            continue
        subj = bk._headers(m).get("subject", "")
        same_subject = norm_subject(subj) == norm_subject(rec["subject"])
        snippet = bk.html_to_text(m.get("snippet", ""))
        score = (1.0 if same_subject else 0.0) + difflib.SequenceMatcher(None, staged[:400], snippet[:400]).ratio()
        if score > best_score:
            best, best_score = m, score
    return (best if best_score >= 0.35 else None), best_score


def still_draft(bk, tok, rec):
    q = f"in:drafts to:{rec['to'][0]} subject:({norm_subject(rec['subject'])[:60]})"
    res = bk.gmail("GET", "messages?" + urllib.parse.urlencode({"q": q, "maxResults": 3}), tok)
    return bool(res.get("messages"))


# --- comparing ---------------------------------------------------------------------
def words(ls):
    return sum(len(ln.split()) for ln in ls)


def sentences(ls):
    return [s for ln in ls for s in re.split(r"(?<=[.!?])\s+", ln) if s.strip()]


def stats(ls):
    ss = sentences(ls)
    return {"lines": len(ls), "words": words(ls), "sentences": len(ss),
            "avg_words_per_sentence": round(words(ls) / len(ss), 1) if ss else 0,
            "list_lines": sum(1 for ln in ls if re.match(r"^(\d+[.)]|[-*•])\s", ln)),
            "exclamations": sum(ln.count("!") for ln in ls)}


def compare(draft, sent):
    sm = difflib.SequenceMatcher(None, draft, sent)
    blocks = []
    for op, a1, a2, b1, b2 in sm.get_opcodes():
        if op == "equal":
            continue
        blocks.append({"op": {"replace": "CHANGED", "delete": "CUT", "insert": "ADDED"}[op],
                       "draft": draft[a1:a2], "sent": sent[b1:b2]})
    kept = difflib.SequenceMatcher(None, "\n".join(draft), "\n".join(sent)).ratio()
    return blocks, round(kept * 100)


def render(rec, msg_hdrs, draft, sent, blocks, kept):
    out = [f"EMAIL  {rec['subject']}  ->  {', '.join(rec['to'])}",
           f"kept {kept}% of the staged text · {len(blocks)} change block(s)"]
    if norm_subject(msg_hdrs.get("subject")) != norm_subject(rec["subject"]):
        out.append(f"SUBJECT  staged: {rec['subject']}\n         sent:   {msg_hdrs.get('subject')}")
    for field in ("to", "cc"):
        staged = sorted(a.lower() for a in rec.get(field, []))
        actual = sorted(a.strip().lower() for a in re.findall(r"[\w.+-]+@[\w.-]+", msg_hdrs.get(field, "")))
        if staged != actual:
            out.append(f"{field.upper()}  staged: {', '.join(staged) or '-'}  sent: {', '.join(actual) or '-'}")
    ds, ss = stats(draft), stats(sent)
    out.append("STATS  " + " · ".join(f"{k} {ds[k]}→{ss[k]}" for k in ds))
    for b in blocks:
        out.append(f"\n{b['op']}")
        for ln in b["draft"]:
            out.append(f"  draft: {ln}")
        for ln in b["sent"]:
            out.append(f"  sent:  {ln}")
    if not blocks:
        out.append("\nSENT AS STAGED: no edits. The draft's moves held up.")
    return "\n".join(out)


def check(args):
    bk = load_bk()
    recs = pending(args.subject)
    if not recs:
        print("sent-learn: no pending drafts recorded" + (f" matching '{args.subject}'" if args.subject else "")
              + f" in {PENDING}")
        return
    toks, sigs, names = {}, {}, {}
    for path, rec in recs:
        mb = rec.get("mailbox", "cody")
        if mb not in toks:
            toks[mb] = bk.access_token(mb, "read")
            sa = bk.gmail("GET", "settings/sendAs", toks[mb])["sendAs"]
            d = next((s for s in sa if s.get("isDefault")), {})
            sigs[mb] = bk.html_to_text(d.get("signature", "")) if d.get("signature") else ""
            # The bare first-name sign-off signed-draft.py adds to a thread reply (same derivation as there).
            # The recorded body never carries it, so without this every threaded send diffs as "ADDED Cody".
            fn = (d.get("displayName") or mb).split()[0]
            names[mb] = fn[:1].upper() + fn[1:]
        tok = toks[mb]
        msg, score = find_sent(bk, tok, rec)
        if not msg:
            age_days = (time.time() - rec["staged_at"]) / 86400
            if still_draft(bk, tok, rec):
                state = "still in Drafts"
            elif age_days > EXPIRE_DAYS:
                retire(path, rec, "expired")
                state = f"expired after {EXPIRE_DAYS} days, nothing sent"
            else:
                state = "not found in Sent or Drafts (deleted, or sent to a different first recipient)"
            print(f"PENDING  {rec['subject']} -> {rec['to'][0]}: {state}\n")
            continue
        hdrs = bk._headers(msg)
        draft, sent = lines_of(rec["body"]), sent_body(bk, msg, sigs[mb])
        if sent and sent[-1] == names[mb] and (not draft or draft[-1] != names[mb]):
            sent = sent[:-1]
        blocks, kept = compare(draft, sent)
        report = render(rec, hdrs, draft, sent, blocks, kept)
        day = datetime.fromtimestamp(int(msg.get("internalDate", "0")) / 1000).strftime("%Y-%m-%d")
        pair = os.path.join(PAIRS, f"{day}-{slug(rec['subject'])}")
        # Two sends in one thread on one day share a subject: suffix the folder so the second never overwrites the first.
        n = 2
        while os.path.exists(os.path.join(pair, "meta.json")) and json.load(open(os.path.join(pair, "meta.json"))).get("sent_message_id") != msg["id"]:
            pair = os.path.join(PAIRS, f"{day}-{slug(rec['subject'])}-{n}")
            n += 1
        os.makedirs(pair, exist_ok=True)
        for name, content in (("draft.txt", "\n".join(draft)), ("sent.txt", "\n".join(sent)), ("diff.txt", report)):
            with open(os.path.join(pair, name), "w") as f:
                f.write(content + "\n")
        meta = {k: rec.get(k) for k in ("mailbox", "to", "cc", "subject", "draft_id", "staged_at_iso")}
        meta.update(sent_message_id=msg["id"], thread_id=msg.get("threadId"), sent_date=hdrs.get("date"),
                    sent_subject=hdrs.get("subject"), kept_pct=kept, change_blocks=len(blocks),
                    stats_draft=stats(draft), stats_sent=stats(sent))
        with open(os.path.join(pair, "meta.json"), "w") as f:
            json.dump(meta, f, indent=2)
        for name in os.listdir(pair):
            os.chmod(os.path.join(pair, name), 0o600)
        retire(path, rec, "sent", {"sent_message_id": msg["id"], "pair": pair})
        print(report)
        print(f"\npair saved: {pair}\n{'=' * 72}\n")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd")
    ap.add_argument("--subject", help="only pending drafts whose subject contains this")
    sub.add_parser("list")
    r = sub.add_parser("record")
    r.add_argument("--mailbox", default="cody")
    r.add_argument("--to", action="append", required=True)
    r.add_argument("--cc", action="append", default=[])
    r.add_argument("--subject", required=True)
    r.add_argument("--body-file", required=True)
    r.add_argument("--draft-id")
    args = ap.parse_args()
    if args.cmd == "record":
        print("recorded:", record(args.to, args.subject, open(args.body_file).read(), args.mailbox, args.cc,
                                  args.draft_id))
    elif args.cmd == "list":
        for _, rec in pending():
            print(f"{rec['staged_at_iso']}  {rec['mailbox']:<6} {rec['to'][0]:<34} {rec['subject']}")
    else:
        check(args)


if __name__ == "__main__":
    main()
