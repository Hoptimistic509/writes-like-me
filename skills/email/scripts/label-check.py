#!/usr/bin/env python3
"""Announcer-label check for /email, /slacksend and /cody bodies.

Flags a line (outside a list item) that opens with a short label and a colon:
"Dates that matter:", "One more: what's the buy-in...", "Next steps:", "Key dates:".
That label names what is coming instead of saying it to the reader. Cody, 2026-12-15:
"Dates that matter" is "AI sloppy", and he rewrote "One more:" as "Out of curiosity...".
(No paths in this script; nothing to configure.)

Passes a lead-in that is a sentence to a person: "Two things I need from you by Friday 12/18:",
"Two questions on your note:", "Deals now change hands on their own:" (more than four words).
List-item labels ("1. How the tiers pay out: ...") pass, because the list makes them skimmable.

Usage: label-check.py <body.txt>   prints "line: text" per hit, exit 0 always (a warning).
"""
import re
import sys

PERSON = re.compile(r"\b(i|i'm|i'll|i've|i'd|me|my|you|your|you're|you'll|we|our|us)\b", re.I)
LIST_ITEM = re.compile(r"^(\d+[.)]|[-*•])\s")
LEAD = re.compile(r"^\*?([A-Za-z][^:]{0,40}?):\*?(\s|$)")


def hits(path):
    with open(path, encoding="utf-8") as fh:
        for n, line in enumerate(fh, 1):
            s = line.strip()
            if not s or LIST_ITEM.match(s) or s.startswith(">"):
                continue
            m = LEAD.match(s)
            if not m:
                continue
            lead = m.group(1).strip()
            if re.search(r"\d$", lead) or "http" in lead.lower():
                continue
            if len(lead.split()) <= 4 and not PERSON.search(lead):
                yield n, s[:90]


if __name__ == "__main__":
    for n, s in hits(sys.argv[1]):
        print(f"{n}:{s}")
