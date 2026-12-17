#!/usr/bin/env python3
"""Banned-words gate (PreToolUse) — words Cody has NEVER said do not ship in his voice.
To adapt it, edit the BANNED regex below to your own never-say list.

Origin: 2026-07-26 — "quietly deleting" passed the phrase-provenance gate because
it was treated as an ordinary adverb. Cody: '"Quietly" and "silently" should get
special do not allow hooks for anything you ever write for me.' Both have ZERO
hits in his corpus and belong to the "failed silently" AI-tell family.

Scope: outbound content surfaces only — Slack MCP send/draft/schedule, Gmail
drafts, and Bash commands that stage/send Slack content (drafts.create,
chat.postMessage, personal-token paths). Ordinary dev work (code, logs, docs)
is NOT policed by this hook; the voice specs cover prose review.

Deny is word-boundary and case-insensitive. On block, the fix is to REWRITE the
sentence without the adverb (usually stronger anyway), not to synonym-swap
("discreetly", "in the background" are the same tell).
"""
import json
import os
import re
import sys

BANNED = re.compile(r"\b(quietly|silently)\b", re.IGNORECASE)

BASH_OUTBOUND = re.compile(
    r"drafts\.(create|update)"
    r"|chat\.(postMessage|update|scheduleMessage)"
    r"|slack-token\.env"
    r"|SLACK_USER_TOKEN"
    r"|hooks\.slack\.com/services",
    re.IGNORECASE,
)

MCP_OUTBOUND_PREFIXES = (
    "mcp__claude_ai_Slack__slack_send_message",
    "mcp__claude_ai_Slack__slack_send_message_draft",
    "mcp__claude_ai_Slack__slack_schedule_message",
    "mcp__claude_ai_Gmail__create_draft",
    "mcp__claude_ai_Gmail__update_draft",
)


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0
    tool = payload.get("tool_name", "")
    tool_input = payload.get("tool_input", {}) or {}
    blob = json.dumps(tool_input)

    outbound = False
    if tool == "Bash":
        outbound = bool(BASH_OUTBOUND.search(tool_input.get("command", "") or ""))
    elif tool.startswith(MCP_OUTBOUND_PREFIXES):
        outbound = True

    if not outbound:
        return 0

    hit = BANNED.search(blob)
    if not hit:
        return 0

    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": (
                        f"BLOCKED: '{hit.group(0)}' is on Cody's never-say list "
                        "(zero corpus hits; 'failed silently' AI-tell family — his directive 2026-07-26). "
                        "Rewrite the sentence WITHOUT the adverb (don't synonym-swap to 'discreetly' / "
                        "'in the background'), then retry."
                    ),
                }
            }
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
