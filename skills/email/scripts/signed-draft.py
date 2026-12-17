#!/usr/bin/env python3
"""Stage (or update in place) a Gmail draft that carries the operator's real signature.

Gmail only inserts a signature in its web composer, so a draft made through the API opens bare.
This reads the default sendAs signature with the mail read token, appends it to an HTML copy of
the gated plain-text body, and creates the draft (or rewrites an existing one with --update).

  signed-draft.py --to a@x.com --to b@y.com --subject "..." --body-file body.txt
  signed-draft.py --update <draft id> --to a@x.com --subject "..." --body-file body.txt

The body file is the gate.sh-passed text WITHOUT a typed sign-off name: the script adds it.
Paragraphs are separated by blank lines. Never sends.

Sign-off (--signature): a NEW email carries the full sendAs signature. A REPLY in a thread
(--reply-to) ends with the operator's bare first name instead ("Cody"), never the whole block:
Cody, 2026-12-03, "I don't need my whole email signature when replying in threads" (he cut it
from every threaded reply he sent that day). Override with --signature full|name|none.
"""
import argparse
import base64
import html as htmllib
import importlib.util
import mimetypes
import os
import re
import sys
from email.message import EmailMessage

BK = os.path.join(os.path.expanduser(os.environ.get("KNOWLEDGE_BASE", "~/knowledge-base")), "tools/mail/mail.py")


NAME_MARK = re.compile(r"\+\{([^{}\n]+)\}|\+([A-Z][A-Za-z'’.-]*(?: [A-Z][A-Za-z'’.-]*))")
NAME_STYLE = "color:#1a73e8;font-weight:bold"


def _bare_names(s):
    return NAME_MARK.sub(lambda m: (m.group(1) or m.group(2)).strip(), s)


def _styled_names(s):
    return NAME_MARK.sub(lambda m: f'<b style="{NAME_STYLE}">{(m.group(1) or m.group(2)).strip()}</b>', s)


# Skimmable HTML (my business partner, 2026-12-04: "bulleted lists, numbered lists... always show up the right way, this is
# really hard to read when there's no indentation"). The gated plain text uses three conventions, all of which
# gate.sh allows and which read fine as plain text too:
#   a paragraph that is one short line ending in ":"   -> a bold section label
#   lines starting "1. " / "2. " ...                   -> a real <ol>, indented
#   lines starting "• "                                -> a real <ul>, indented
#   inside a list item, "Short label: rest"            -> the label in bold (label of 1-5 words)
P_STYLE = "margin:0 0 12px 0"
H_STYLE = "margin:18px 0 6px 0;font-weight:bold"
L_STYLE = "margin:0 0 12px 0;padding-left:24px"
LI_STYLE = "margin:0 0 6px 0"
_OL = re.compile(r"^\s*\d+[.)]\s+")
_UL = re.compile(r"^\s*•\s+")
_LEAD = re.compile(r"^([A-Z][^:.!?]{0,40}?):\s+(?=\S)")


_URL = re.compile(r"(https?://[^\s<]+[^\s<.,)])")


def _inline(s):
    # Bare URLs become real links in the HTML part (they stay bare in the plain part).
    return _URL.sub(r'<a href="\1">\1</a>', _styled_names(htmllib.escape(s, quote=False)))


def _item(s):
    m = _LEAD.match(s)
    if m and len(m.group(1).split()) <= 5:
        return f"<b>{_inline(m.group(1))}:</b> " + _inline(s[m.end():])
    return _inline(s)


def _render_para(p):
    lines = [ln for ln in p.split("\n") if ln.strip()]
    if len(lines) == 1 and lines[0].rstrip().endswith(":") and len(lines[0]) <= 70 and not _OL.match(lines[0]) and not _UL.match(lines[0]):
        return f'<p style="{H_STYLE}">{_inline(lines[0].rstrip())}</p>'
    out, i = [], 0
    if (len(lines) > 1 and lines[0].rstrip().endswith(":") and len(lines[0]) <= 70
            and (_OL.match(lines[1]) or _UL.match(lines[1]))):
        out.append(f'<p style="{H_STYLE}">{_inline(lines[0].rstrip())}</p>')
        i = 1
    while i < len(lines):
        for rx, tag in ((_OL, "ol"), (_UL, "ul")):
            if rx.match(lines[i]):
                items = []
                while i < len(lines) and rx.match(lines[i]):
                    items.append(f'<li style="{LI_STYLE}">{_item(rx.sub("", lines[i], count=1))}</li>')
                    i += 1
                out.append(f'<{tag} style="{L_STYLE}">' + "".join(items) + f"</{tag}>")
                break
        else:
            run = []
            while i < len(lines) and not _OL.match(lines[i]) and not _UL.match(lines[i]):
                run.append(_inline(lines[i])); i += 1
            out.append(f'<p style="{P_STYLE}">' + "<br>".join(run) + "</p>")
    return "".join(out)


def load_bk():
    spec = importlib.util.spec_from_file_location("bkmail", BK)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mailbox", default="cody")
    ap.add_argument("--to", action="append", required=True)
    ap.add_argument("--cc", action="append", default=[])
    ap.add_argument("--subject", required=True)
    ap.add_argument("--body-file", required=True)
    ap.add_argument("--update", metavar="DRAFT_ID", help="rewrite this draft instead of creating one")
    ap.add_argument("--reply-to", metavar="MESSAGE_ID",
                    help="stage as a reply in that message's thread (a message id from `mail search`)")
    ap.add_argument("--attach", action="append", default=[], metavar="PATH",
                    help="attach a file (repeat for several); the reader sees the file's basename")
    ap.add_argument("--signature", choices=["full", "name", "none"],
                    help="full sendAs block, bare first name, or nothing. Default: name on a --reply-to "
                         "thread reply, full on a new email")
    args = ap.parse_args()
    sign = args.signature or ("name" if args.reply_to else "full")
    for path in args.attach:
        if not os.path.isfile(path):
            sys.exit(f"signed-draft: attachment not found: {path}")

    bk = load_bk()
    send_as = bk.gmail("GET", "settings/sendAs", bk.access_token(args.mailbox, "read"))["sendAs"]
    default = next((s for s in send_as if s.get("isDefault")), None)
    sig = (default or {}).get("signature", "")
    if sign == "full" and not sig:
        sys.exit("signed-draft: the default sendAs has no signature; set one in Gmail or stage with mail draft")
    # If the sendAs entry has an empty displayName, the fallback is the mailbox key ("cody"):
    # capitalize it, or a thread reply signs off lowercase "cody" (caught 2026-12-03).
    first_name = ((default or {}).get("displayName") or args.mailbox).split()[0]
    first_name = first_name[:1].upper() + first_name[1:]

    raw_paras = [p.strip() for p in open(args.body_file).read().split("\n\n") if p.strip()]
    # A person with a to-do is marked "+First Last" (or "+{Any Name}" for one or three words) in the gated
    # text. Gmail has no @-mentions, so the plus did nothing for the reader (Cody, 2026-11-23): the HTML part
    # shows the name in blue bold, and the plain-text part shows the bare name.
    paras = [_bare_names(p) for p in raw_paras]
    body_html = "".join(_render_para(p) for p in raw_paras)
    if sign == "full":
        html = ('<div dir="ltr">' + body_html
                + '<div class="gmail_signature" data-smartmail="gmail_signature">' + sig + "</div></div>")
        text = "\n\n".join(paras) + "\n\n" + bk.html_to_text(sig).strip() + "\n"
    elif sign == "name":
        html = '<div dir="ltr">' + body_html + "<p>" + htmllib.escape(first_name) + "</p></div>"
        text = "\n\n".join(paras) + "\n\n" + first_name + "\n"
    else:
        html = '<div dir="ltr">' + body_html + "</div>"
        text = "\n\n".join(paras) + "\n"

    msg = EmailMessage()
    msg["To"] = ", ".join(args.to)
    if args.cc:
        msg["Cc"] = ", ".join(args.cc)
    msg["Subject"] = args.subject
    thread_id = None
    if args.reply_to:
        orig = bk.gmail("GET", f"messages/{args.reply_to}?format=metadata&metadataHeaders=Message-ID"
                        "&metadataHeaders=References", bk.access_token(args.mailbox, "read"))
        hdrs = {h["name"].lower(): h["value"] for h in orig["payload"].get("headers", [])}
        mid = hdrs.get("message-id")
        if mid:
            msg["In-Reply-To"] = mid
            msg["References"] = (hdrs.get("references", "") + " " + mid).strip()
        thread_id = orig["threadId"]
    msg.set_content(text)
    msg.add_alternative(html, subtype="html")
    for path in args.attach:
        ctype, _ = mimetypes.guess_type(path)
        maintype, subtype = (ctype or "application/octet-stream").split("/", 1)
        with open(path, "rb") as f:
            msg.add_attachment(f.read(), maintype=maintype, subtype=subtype, filename=os.path.basename(path))
    payload = {"message": {"raw": base64.urlsafe_b64encode(msg.as_bytes()).decode()}}
    if thread_id:
        payload["message"]["threadId"] = thread_id

    tok = bk.access_token(args.mailbox, "compose")
    if args.update:
        r = bk.gmail("PUT", "drafts/" + args.update, tok, payload)
    else:
        r = bk.gmail("POST", "drafts", tok, payload)
    print(f"draft {'updated' if args.update else 'created'}: id={r['id']} from={default['sendAsEmail']} "
          f"signature={sign} -> https://mail.google.com/mail/u/0/#drafts")
    # Remember what was staged so "sent" can diff it against what the operator actually sent.
    try:
        spec = importlib.util.spec_from_file_location(
            "sentlearn", os.path.join(os.path.dirname(os.path.abspath(__file__)), "sent-learn.py"))
        sl = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sl)
        rec = sl.record(args.to, args.subject, "\n\n".join(paras) + "\n", args.mailbox, args.cc, r["id"],
                        r.get("message", {}).get("id"), r.get("message", {}).get("threadId"))
        print(f"recorded for sent-learn: {rec}")
    except Exception as e:  # never block staging on the learning ledger
        print(f"sent-learn record skipped: {e}", file=sys.stderr)
    print("--- text version ---")
    print(text)


if __name__ == "__main__":
    main()
