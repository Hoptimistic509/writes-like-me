# /cody — mechanical audit checklist

Run these against the finished draft. Every hit is a bug to fix, not a judgment call.

## The strike grep (run on the file, fix every hit)

```bash
grep -nEi -- '—|–|;|\bhonest(ly)?\b|the truth is|to be honest|quietly|silently|discreetly|behind the scenes|seamless|elevate|delve|dive in|unlock|game.chang|leverag(e|ing) (a|the|your|our|it)|take the wheel|failed silently|i hope this finds you well|circling back|great question|i.d be happy to|let.s dive' <file>
```

Notes:
- `—` and `–` (typographic dashes): zero, everywhere, every register. ASCII `--` gets flagged too when used as a sentence break; hyphens inside compound words are fine.
- `;` semicolons: effectively never.
- "leverage" as a NOUN in a quoted client phrase can survive; as a verb it dies.
- "honest": the whole family dies, including adjectival framing ("the honest field"). Say the plain thing.
- "quietly/silently": banned in ANY construction (Cody 2026-07-26, hook-enforced on outbound surfaces by `hooks/banned-words-gate.py` in this repo). Synonym swaps are the same tell.

## The "we" scan

```bash
grep -noEi '\b(we|our|us|ours)\b' <file> | head -40
```

Each hit is a bug unless: (1) company-vs-outside-vendor contrast that's load-bearing, or (2) Cody-and-the-reader together. Everything else → "I".

## The self-reference scan (bodies shipping under his identity)

His own first name in third person = bug ("Cody's channel" → "my channel"). See /slacksend step 5a.

## Provenance greps (distinctive constructions only)

```bash
grep -ci "candidate phrase" \
  ~/[your-knowledge-base]/voice-corpus/my-work-chat.txt \
  ~/[your-knowledge-base]/voice-corpus/my-texts.txt
```

Police openers, closers, labels, signature turns. Ordinary connective words are not policed. Zero hits on a distinctive construction → rewrite from something attested. Add `~/.cody-voice/corpus.txt` to the grep when present.

## Register quick-cards

**Conversational (Slack/DM/text):** answer first · fragments are complete answers · "Hey [name]" then straight in · "just" as softener (seasoning, not carpet) · "no worries" pressure-release · one dry beat at the END, flat · "!!" only for real wins · no ceremony, no windup.

**Professional Dial deltas:** profanity out · apostrophes restored · lol/haha out but the dryness stays in the sentence structure · exclamations rationed to 1–2 · trailing "…" becomes a period.

**Written/letter:** comma-driven rhythm · CAPS on one word · bold the key noun · numbered lists for procedure · parentheses for asides · service orientation said plainly · no apologies, action instead · "At your service," close on Brief-class letters only.

**Long-form/essay (>400w):** cold-open on a binary question or confession · "Let me back up" rewind when context is owed · setup-then-deflate once per section · claim → one-word verdict paragraph · planted callback returns at the close · aphorism landing · bracketed DISCLAIMERS for meta · incentive lens as the analytical default · self-deprecating expertise (confess the fumble first).

**Reader-facing artifact (proposal/deck/landing):** everything in COPY-RULES — 5th grader without talking down · zero clever · ink is free so teach · rulebook framing per section · receipts not theory · never shame · no hollow "we" (anchor the narrator) · translate every coder word with an example · front door zero insider vocab · cold-read gate mandatory.

## The fidelity test (final, in order)

1. Does the answer/verdict come first?
2. One dry deadpan beat max per section, delivered flat, never announced?
3. Strike grep clean? Em-dashes zero?
4. Any verbatim line lifted from spec/corpus → rewritten fresh?
5. "We" scan clean? Narrator anchored?
6. Would a 5th grader keep up without feeling talked down to?
7. Cold read ran (reader-facing) and its catches fixed?
8. Would Cody wince? The human cold read is the final gate — the rules score the draft, he passes it.
