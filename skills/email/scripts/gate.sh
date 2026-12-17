#!/usr/bin/env bash
# /email copy gate — runs over the plain-text body BEFORE mail stages anything.
# Exit non-zero on any hard failure. Usage: gate.sh <body.txt>
# Hard fails: em-dashes, semicolons, quietly/silently, AI strike list, markdown markers,
#             agent names, third-person self-reference. Warnings: "we/our/us", timezone-less times.
set -u
f="${1:?usage: gate.sh <body.txt>}"; fail=0
hit() { echo "  ✗ $1"; fail=1; }
warn() { echo "  ⚠ $1"; }
g() { grep -n -i -E "$1" "$f"; }

g '—|–|--' >/dev/null && hit "em-dash / spaced-hyphen pivot (use comma, colon, period, CAPS):" && g '—|–|--'
g ';' >/dev/null && hit "semicolon:" && g ';'
g '\b(quietly|silently|discreetly|behind the scenes|under the radar|in the background)\b' >/dev/null && hit "banned adverb family (rewrite the sentence, no synonym swap):" && g '\b(quietly|silently|discreetly|behind the scenes|under the radar|in the background)\b'
STRIKE='\b(seamless(ly)?|elevate|delve|unlock|game.?changer|leverage|honestly|the honest truth|circling back|dive in|dive into|take the wheel|I hope this finds you|I.d be happy to|great question|I.d love to)\b'
g "$STRIKE" >/dev/null && hit "AI strike-list phrase:" && g "$STRIKE"
g '^\s*#|\*\*|^\s*[-*] |`|\[[^]]+\]\(http' >/dev/null && hit "markdown in a plain-text email (bold/headers/bullets/backticks/[label](url)); mail sends text/plain:" && g '^\s*#|\*\*|^\s*[-*] |`|\[[^]]+\]\(http'
g '\b(Claude|the agent|our AI|an AI|the fleet|Claude Code)\b' >/dev/null && hit "AI reference in the body (reader sees one human):" && g '\b(Claude|the agent|our AI|an AI|the fleet|Claude Code)\b'
# AGENT_NAMES: pipe-separated names of your own AI agents/personas; set it in your environment.
AGENT_NAMES="${AGENT_NAMES:-ExampleAgentOne|ExampleAgentTwo}"
g "\\b($AGENT_NAMES)\\b" >/dev/null && warn "agent name present. Fine if it is a real human who shares the name; a bug if it credits the agent:" && g "\\b($AGENT_NAMES)\\b"
g "\bCody('s| is| will| can| has)\b" >/dev/null && hit "third-person self-reference (the sender is I/me/my):" && g "\bCody('s| is| will| can| has)\b"

n_we=$(grep -o -i -E '\b(we|our|us|we.re|we.ll|we.ve)\b' "$f" | wc -l | tr -d ' ')
[ "$n_we" -gt 0 ] && warn "$n_we first-person-plural hits. Each is a bug unless company-vs-vendor or Cody-and-reader:" && g '\b(we|our|us|we.re|we.ll|we.ve)\b'
g '\b[0-9]{1,2}(:[0-9]{2})?\s?(am|pm)\b' >/dev/null && ! g '\b(ET|PT|CT|MT|EST|EDT|PST|PDT|CST|CDT|MST|MDT|Eastern|Pacific|Central|Mountain)\b' >/dev/null && warn "clock time with no timezone. Fine only if an invite carries it; say so in the report."
n_ex=$(grep -o '!' "$f" | wc -l | tr -d ' '); [ "$n_ex" -gt 3 ] && warn "$n_ex exclamation marks (ration 1-2 in professional register)"
labels=$(python3 "$(dirname "$0")/label-check.py" "$f" 2>/dev/null)
[ -n "$labels" ] && warn "announcer label: a few words + colon that names what's coming instead of saying it. Write the sentence you'd say to the reader, or a lead-in that carries your reason or tone (Cody 2026-12-15: \"One more:\" became \"Out of curiosity...\"):" && echo "$labels"

[ $fail -eq 0 ] && echo "  ✓ gate passed: $f" || echo "  gate FAILED: fix the body, do not stage"
exit $fail
