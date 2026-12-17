#!/usr/bin/env python3
"""Create a Slack user draft with native rich-text Block Kit content."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import urllib.parse
import urllib.request
import uuid


FAUX_LIST_MARKER = re.compile(r"(?m)^[ \t]*(?:[•*-]|\d+[.)])\s+\S")
RAW_MENTION_MARKUP = re.compile(r"<@[UW][A-Z0-9]+(?:\|[^>]+)?>")


# Machines differ in where the operator's own xoxp lives and what the key is
# called. The helper resolves both itself so callers never name the token on
# the command line (the Bash slack-send gate denies any command that does).
DEFAULT_TOKEN_FILES = (
    Path.home() / ".config" / "me" / "slack-token.env",
    Path.home() / ".config" / "agents" / "slack-read.env",  # a read-token file some setups use; optional
)
TOKEN_KEYS = ("SLACK_USER_TOKEN", "SLACK_READ_TOKEN")


def read_token_file(token_file: Path) -> str:
    if not token_file.exists():
        return ""
    found: dict[str, str] = {}
    for raw_line in token_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        found[key.strip().removeprefix("export ").strip()] = value.strip().strip("'\"")
    for key in TOKEN_KEYS:
        if found.get(key):
            return found[key]
    return ""


def load_user_token(token_file: Path | None) -> str:
    token = os.environ.get("SLACK_USER_TOKEN", "").strip()
    candidates = (token_file,) if token_file else DEFAULT_TOKEN_FILES
    for candidate in candidates:
        if token:
            break
        token = read_token_file(candidate)

    if not token:
        searched = ", ".join(str(path) for path in candidates)
        raise RuntimeError(
            f"No Slack user token ({' or '.join(TOKEN_KEYS)}) in the environment or {searched}"
        )
    if not token.startswith("xoxp-"):
        raise RuntimeError(
            "Slack personal drafts require an xoxp user token. "
            "xoxb bot tokens cannot own a human user's Drafts & sent item."
        )
    return token


def validate_blocks(
    blocks: object,
    expected_list_items: int | None,
    expected_users: list[str],
) -> dict[str, object]:
    if not isinstance(blocks, list) or not blocks:
        raise RuntimeError("--blocks-json must be a non-empty JSON array")

    list_items = 0
    users: set[str] = set()

    def walk(node: object) -> None:
        nonlocal list_items
        if isinstance(node, list):
            for child in node:
                walk(child)
            return
        if not isinstance(node, dict):
            return

        node_type = node.get("type")
        if node_type == "text":
            text = node.get("text")
            if not isinstance(text, str):
                raise RuntimeError("Every rich-text text element needs a string text value")
            if FAUX_LIST_MARKER.search(text):
                raise RuntimeError(
                    "Rejected faux list marker in a text element. "
                    "Use a rich_text_list block so Slack creates real list items."
                )
            if RAW_MENTION_MARKUP.search(text):
                raise RuntimeError(
                    "Rejected raw <@USER_ID> mention markup in a text element. "
                    "Use a native user element."
                )
        elif node_type == "user":
            user_id = node.get("user_id")
            if not isinstance(user_id, str) or not user_id.startswith("U"):
                raise RuntimeError("Every user element needs a Slack U… user_id")
            users.add(user_id)
        elif node_type == "link":
            # 2026-12-15: a draft whose deal numbers were links styled as code reached Cody with
            # no clickable links, and he deleted it ("it had no hyperlinks"). Links carry the proof; never code-style one.
            if (node.get("style") or {}).get("code"):
                raise RuntimeError(
                    "Rejected a code-styled link: Slack shows it without the hyperlink. "
                    "Drop the code style on links (code-style plain IDs only)."
                )
            if not str(node.get("url", "")).startswith(("https://", "http://", "mailto:")):
                raise RuntimeError("Every link element needs an absolute url")
        elif node_type == "rich_text_list":
            style = node.get("style")
            elements = node.get("elements")
            if style not in {"bullet", "ordered"}:
                raise RuntimeError("rich_text_list style must be bullet or ordered")
            if not isinstance(elements, list) or not elements:
                raise RuntimeError("rich_text_list must contain at least one list item")
            if any(
                not isinstance(item, dict) or item.get("type") != "rich_text_section"
                for item in elements
            ):
                raise RuntimeError(
                    "Every rich_text_list item must be a rich_text_section"
                )
            list_items += len(elements)

        walk(node.get("elements", []))

    walk(blocks)

    if expected_list_items is not None and list_items != expected_list_items:
        raise RuntimeError(
            f"Expected {expected_list_items} native list items, found {list_items}"
        )

    missing_users = sorted(set(expected_users) - users)
    if missing_users:
        raise RuntimeError(
            "Missing required native user mention(s): " + ", ".join(missing_users)
        )

    return {"list_items": list_items, "users": sorted(users)}


KNOWLEDGE_BASE = Path(os.path.expanduser(os.environ.get("KNOWLEDGE_BASE", "~/knowledge-base")))

# Optional: an extra gate script that checks client-facing drafts for work they put on the reader.
# If none of these files exists, that check is skipped by the code below as before.
ZERO_LIFT_GATES = (
    KNOWLEDGE_BASE / "hooks" / "zero-lift-gate.py",
    Path.home() / ".claude" / "hooks" / "zero-lift-gate.py",
)


def flatten_text(blocks: object) -> str:
    """The words a reader sees: text elements plus @mentions, list items on their own lines."""
    out: list[str] = []

    def walk(node: object) -> None:
        if isinstance(node, list):
            for child in node:
                walk(child)
            return
        if not isinstance(node, dict):
            return
        kind = node.get("type")
        if kind == "text":
            out.append(str(node.get("text", "")))
        elif kind == "user":
            out.append(f"@{node.get('user_id', '')}")
        elif kind == "link":
            out.append(str(node.get("text") or node.get("url", "")))
        # Render these the way slack-learn.py renders the posted mrkdwn (<!channel> -> @channel,
        # <#C1> -> @C1). Dropping them made every @channel post diff as an edit (2026-11-18).
        elif kind == "broadcast":
            out.append(f"@{node.get('range', '')}")
        elif kind == "channel":
            out.append(f"@{node.get('channel_id', '')}")
        elif kind == "emoji":
            out.append(f":{node.get('name', '')}:")
        elif kind in {"rich_text_section", "rich_text_list"} and out:
            out.append("\n")
        walk(node.get("elements", []))

    walk(blocks)
    return "".join(out).strip()


def zero_lift_check(channel: str, blocks: object) -> None:
    """Run the same Zero-Lift Gate the Slack MCP draft/send hook runs (2026-11-08: this
    xoxp path, the skill's canonical draft path, skipped it, and a draft asking a client
    to create CRM users that our own login could create went out unchecked).
    The gate decides which channels are client-facing. ZERO_LIFT_GATE=off is the
    operator-only escape hatch, honoured inside the gate itself.
    The gate script is optional: if none is installed, this check is skipped with a
    note and the draft is staged on the other checks alone (set ZERO_LIFT_GATE_REQUIRED=1
    to fail closed instead)."""
    gate = next((g for g in ZERO_LIFT_GATES if g.exists()), None)
    if gate is None:
        if os.environ.get("ZERO_LIFT_GATE", "").lower() == "off":
            return
        if os.environ.get("ZERO_LIFT_GATE_REQUIRED", "") == "1":
            raise RuntimeError(
                "Zero-Lift Gate not found (looked in " + ", ".join(map(str, ZERO_LIFT_GATES))
                + "); refusing to stage a possibly client-facing draft unchecked"
            )
        sys.stderr.write("No Zero-Lift Gate script installed; skipping that check.\n")
        return
    payload = {
        "tool_name": "mcp__claude_ai_Slack__slack_send_message_draft",
        "tool_input": {"channel_id": channel, "message": flatten_text(blocks)},
    }
    result = subprocess.run(
        [sys.executable, str(gate)], input=json.dumps(payload),
        capture_output=True, text=True, timeout=60,
    )
    if result.returncode == 2:
        raise RuntimeError(result.stderr.strip() or "Zero-Lift Gate blocked this draft")
    if result.stderr.strip():
        sys.stderr.write(result.stderr)


# Opener variety. Cody, 2026-12-01, after three replies to one client in two hours all opened "@name … done ✅"
# (he changed the third to "donezo"): "When we're firing a bunch of edits we need to mix up the opener."
OPENER_WINDOW_S = 36 * 3600
OPENER_BREAK = re.compile(r":[a-z0-9_+\-]+:|[.!?,;:\n]")


def opener_of(text: str) -> str:
    """The words before the first emoji or punctuation, @mentions dropped, at most three, lower-case."""
    body = re.sub(r"@[UW][A-Z0-9]{6,}|@(?:channel|here|everyone)\b", " ", text or "").strip()
    chunk = OPENER_BREAK.split(body, maxsplit=1)[0]
    return " ".join(re.findall(r"[a-z0-9']+", chunk.lower())[:3])


def openers_clash(a: str, b: str) -> bool:
    """Same opener, or the same last word ("done" vs "both done")."""
    return bool(a and b) and (a == b or a.split()[-1] == b.split()[-1])


def opener_check(channel: str, blocks: object) -> None:
    """Refuse a draft whose opener repeats one of the operator's messages, or another staged draft, in the same
    conversation inside OPENER_WINDOW_S. Reads Slack read-only through slack-learn's api(); if Slack can't be
    read the draft is not blocked (a warning goes to stderr)."""
    mine = opener_of(flatten_text(blocks))
    if not mine:
        return
    import importlib.util
    import time
    spec = importlib.util.spec_from_file_location("slack_learn", Path(__file__).with_name("slack-learn.py"))
    sl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sl)
    since = time.time() - OPENER_WINDOW_S
    seen: list[tuple[str, str]] = []  # (when, text)
    pending = Path(sl.PENDING)
    if pending.is_dir():
        for path in pending.glob("*.json"):
            try:
                rec = json.loads(path.read_text())
            except (OSError, ValueError):
                continue
            if rec.get("channel") == channel and float(rec.get("staged_at", 0)) >= since:
                seen.append((f"staged draft {rec.get('staged_at_iso', '')}", rec.get("body", "")))
    try:
        me = sl.api("auth.test").get("user_id")
        top = sl.api("conversations.history", channel=channel, oldest=f"{since:.6f}", limit=50).get("messages", [])
        msgs = list(top)
        for m in [m for m in top if m.get("reply_count")][:10]:
            msgs += sl.api("conversations.replies", channel=channel, ts=m["ts"], oldest=f"{since:.6f}", limit=50).get("messages", [])[1:]
        for m in msgs:
            if m.get("user") == me and float(m.get("ts", 0)) >= since:
                seen.append((f"sent {m['ts']}", sl.slack_plain(m.get("text", ""))))
    except Exception as exc:  # noqa: BLE001
        sys.stderr.write(f"opener check: could not read the conversation ({exc}); not blocking\n")
    for when, text in seen:
        theirs = opener_of(text)
        if openers_clash(mine, theirs):
            raise RuntimeError(
                f'Opener "{mine}" repeats one already used in this conversation ({when}: "{text.strip()[:80]}"). '
                "Cody 2026-12-01: \"When we're firing a bunch of edits we need to mix up the opener.\" "
                "Open differently, or pass --allow-repeat-opener if the repeat is deliberate."
            )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--channel", required=True)
    parser.add_argument("--thread")
    parser.add_argument("--blocks-json", required=True)
    parser.add_argument("--expect-list-items", type=int)
    parser.add_argument("--expect-user", action="append", default=[])
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--token-file", type=Path, default=None)
    parser.add_argument("--source", default="slacksend", help="which skill staged it, for slack-learn (slacksend, se, respond, agent)")
    parser.add_argument("--allow-repeat-opener", action="store_true", help="skip the opener-variety check (a deliberate repeat)")
    args = parser.parse_args()

    blocks = json.loads(args.blocks_json)
    validation = validate_blocks(
        blocks,
        expected_list_items=args.expect_list_items,
        expected_users=args.expect_user,
    )
    zero_lift_check(args.channel, blocks)
    if not args.allow_repeat_opener:
        opener_check(args.channel, blocks)
    if args.validate_only:
        print(json.dumps({"ok": True, "validation": validation}))
        return 0

    destination = {"channel_id": args.channel}
    if args.thread:
        destination["thread_ts"] = args.thread

    data = urllib.parse.urlencode(
        {
            "token": load_user_token(args.token_file),
            "blocks": json.dumps(blocks, separators=(",", ":")),
            "client_msg_id": str(uuid.uuid4()),
            "destinations": json.dumps([destination], separators=(",", ":")),
            "file_ids": "[]",
            "is_from_composer": "false",
        }
    ).encode()

    request = urllib.request.Request(
        "https://slack.com/api/drafts.create",
        data=data,
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.load(response)

    safe_result = {
        "ok": bool(result.get("ok")),
        "draft_id": (result.get("draft") or {}).get("id"),
        "error": result.get("error"),
        "validation": validation,
    }
    if safe_result["ok"] and not safe_result["draft_id"]:
        safe_result["ok"] = False
        safe_result["error"] = "Slack returned success without a draft_id"
    if safe_result["error"] == "attached_draft_exists":
        # 2026-12-03: a stale draft promising work the run had already finished sat in the
        # client's thread. Cody opened Slack, read it as the agent's answer and asked "Why is it not done?"
        safe_result["hint"] = (
            "A draft already sits in this thread and it is NOT this text. Lead your report to the operator "
            "with: the draft in that thread is out of date, not this run's answer; delete it in Slack, then "
            "this reply gets staged (or paste the text below). Give the reply in chat meanwhile. Never retry blind."
        )
    if safe_result["ok"]:
        # Learning loop: record the staged text so slack-learn.py can diff it against what actually gets posted.
        # Never blocks the draft: a recording failure is reported, not raised.
        try:
            import importlib.util
            spec = importlib.util.spec_from_file_location("slack_learn", Path(__file__).with_name("slack-learn.py"))
            sl = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(sl)
            safe_result["recorded"] = sl.record(args.channel, sl.blocks_text(blocks), args.source,
                                                thread=args.thread, draft_id=safe_result["draft_id"])
        except Exception as exc:  # noqa: BLE001
            safe_result["recorded"] = f"not recorded: {exc}"
    print(json.dumps(safe_result))
    return 0 if safe_result["ok"] else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        raise SystemExit(1)
