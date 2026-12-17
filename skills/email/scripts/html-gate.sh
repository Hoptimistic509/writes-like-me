#!/usr/bin/env bash
# HTML email render gate — runs over an HTML email body BEFORE it is drafted, pasted
# into a composer, or handed to the operator. Exit non-zero on any hard failure.
#
#   Usage: html-gate.sh <body.html>
#
# Sibling of gate.sh. gate.sh guards the PLAIN-TEXT mail lane; this one guards every
# HTML lane (gmail-local draft_email, claude_ai_Gmail create_draft, composer paste).
# Neither is a substitute for the other.
#
# The invariant this exists to protect:
#
#   THE BODY MUST RENDER FULL-WIDTH IN THE READER'S WINDOW.
#
# "Use htmlBody instead of plain text" was only ever the *means*. Shipping HTML and then
# constraining it with `max-width:640px` reproduces the exact narrow, cropped-looking
# column the rule was written to prevent — which is how a 2026-09-02 email to a client
# went out wrapped despite satisfying every check that existed at the time.
#
# Hard fails: any width constraint, escaped HTML entities, hard-wrapped <p> source,
#             em/en dashes, curly quotes, AI strike list.
# Warnings:   marketing-template chrome on a personal note.
set -u
f="${1:?usage: html-gate.sh <body.html>}"; fail=0
hit()  { echo "  ✗ $1"; fail=1; }
warn() { echo "  ⚠ $1"; }

# Visible text: strip tags, decode the entities Gmail actually emits. Prose checks run
# here so a dash hiding inside markup cannot pass by being "in the HTML, not the copy."
txt="$(mktemp)"; trap 'rm -f "$txt" "$nopix"' EXIT
perl -0777 -pe 's/<(script|style)\b.*?<\/\1>//gis; s/<[^>]+>/ /g;
                s/&nbsp;/ /g; s/&quot;/"/g; s/&#39;/'"'"'/g; s/&amp;/&/g;
                s/&lt;/</g; s/&gt;/>/g; s/[ \t]+/ /g' "$f" > "$txt"

# Images carry legitimate width attributes (logos, the HubSpot tracking pixel). The
# width ban is about the *container*, so drop img tags before measuring.
nopix="$(mktemp)"; perl -0777 -pe 's/<img\b[^>]*>//gis' "$f" > "$nopix"

# ── 1. WIDTH. The narrow-column bug. Nothing else caught this. ──────────────────────────────
W='max-width|min-width|width[[:space:]]*:[[:space:]]*[0-9]|<center\b|width[[:space:]]*=[[:space:]]*["'"'"']?[0-9]+|margin[[:space:]]*:[[:space:]]*0[[:space:]]+auto|margin-(left|right)[[:space:]]*:[[:space:]]*auto'
if grep -n -i -E "$W" "$nopix" >/dev/null; then
  hit "WIDTH CONSTRAINT — the reader gets a narrow column with dead space beside it."
  grep -n -i -E "$W" "$nopix"
  echo "     A personal email has no container. Delete the width; keep font/size/line-height if you want."
fi

# ── 2. Escaped markup (2026-08-21, a contractor draft: reader saw literal <p> tags) ──
E='&lt;[/]?(p|div|br|b|strong|em|i|u|ul|ol|li|a|span|table|tr|td|h[1-6])\b'
grep -n -i -E "$E" "$f" >/dev/null && { hit "HTML-ESCAPED TAGS — these render as visible literal text:"; grep -n -i -E "$E" "$f"; }

# ── 3. Hard-wrapped source inside a paragraph. Carries through in some clients. ────────
wrapped="$(perl -0777 -ne 'while (/<p\b[^>]*>(.*?)<\/p>/gis) { my $b=$1; if ($b =~ /\n/) {
    my $s=$b; $s=~s/\s+/ /g; $s=substr($s,0,70); print "     $s...\n" } }' "$f")"
[ -n "$wrapped" ] && { hit "HARD-WRAPPED <p> SOURCE — put each paragraph on ONE unbroken line:"; echo "$wrapped"; }

# ── 4. Punctuation + AI tells, measured on the rendered text, not the markup. ──────────
D='—|–|[[:space:]]--[[:space:]]'
grep -n -E "$D" "$txt" >/dev/null && { hit "em-dash / en-dash / spaced-hyphen pivot (comma, colon, period, parens):"; grep -n -E "$D" "$txt"; }
Q='[“”‘’]'
grep -n -E "$Q" "$txt" >/dev/null && { hit "curly quotes (pandoc smart typography? use -f markdown-smart):"; grep -n -E "$Q" "$txt"; }
STRIKE='\b(seamless(ly)?|elevate|delve|unlock|game.?changer|leverage|honestly|the honest truth|circling back|dive in|dive into|I hope this finds you|I.d be happy to|great question|I.d love to|no agenda|just wanted to)\b'
grep -n -i -E "$STRIKE" "$txt" >/dev/null && { hit "AI strike-list phrase:"; grep -n -i -E "$STRIKE" "$txt"; }
A='\b(never|nobody|cannot|bulletproof|every single|always|guarantee[ds]?|immediately|right away|ASAP)\b'
grep -n -i -E "$A" "$txt" >/dev/null && { warn "absolute / superlative / urgency word (writing-voice rules 9 and 10) — justify or rewrite:"; grep -n -i -E "$A" "$txt"; }

# ── 5. Marketing chrome on what should read as a personal note. ────────────────────────
C='background(-color)?[[:space:]]*:|border-radius|box-shadow|text-transform|letter-spacing|!important'
grep -n -i -E "$C" "$nopix" >/dev/null && { warn "marketing-template chrome — a note to someone he knows should read personal, not designed:"; grep -n -i -E "$C" "$nopix"; }

if [ $fail -eq 0 ]; then
  echo "  ✓ html gate passed: $f"
else
  echo "  html gate FAILED: fix the body, do not draft or paste it"
fi
exit $fail
