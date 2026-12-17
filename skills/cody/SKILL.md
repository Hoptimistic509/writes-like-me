---
name: cody
description: Rewrite any copy into Cody's real voice — artifacts, proposals, decks, landing pages, emails, letters, Slack bodies, doc prose. Trigger on "/cody", "make this sound like me", "cody voice pass", "rewrite with my copy rules", "my voice", "cody copy rules", and run it AUTOMATICALLY before shipping any reader-facing or client-facing text under Cody's name that another skill didn't already voice-gate. Do NOT trigger for staging Slack (/slacksend) or a separate client-reply drafting skill, if you keep one. Those run this pass internally; /cody is the standalone transform for everything they don't cover.
---

# /cody — make the copy sound like Cody

Transforms existing copy (or drafts new copy) through Cody's canonical voice system. The rules are not in this file — they live in four canonical docs this skill routes between. This file is the ROUTER and the MECHANICAL PASS ORDER.

## Context required (read before rewriting one word)

| Source | What it governs |
|---|---|
| `~/[your-knowledge-base]/standards/voice-conversational-spec.md` | How he actually talks/texts. §0 provenance gate. Professional Dial. |
| `~/[your-knowledge-base]/standards/voice-spec.md` | Written/client register, punctuation, FULL strike list (~line 57), essay architecture, "At your service," close. |
| `~/[your-knowledge-base]/standards/copy-rules.md` | **Canonical, 17 rules.** Reader-facing artifact copy: 5th grader, zero clever, receipts, translate coder words, cold-read gate, no hollow "we". **Read the `→ Write instead` line on every rule: that is the drafting instruction. The bold prohibition is the check.** |
| `~/[your-knowledge-base]/voice-corpus/` | The phrase whitelist (`my-work-chat.txt`, `my-texts.txt`). Corpus = allowlist, not decoration. |

## Step 1 — Route the register

| Surface | Register |
|---|---|
| Slack / DM / text / client-channel message | Conversational spec (+ Professional Dial for clients) |
| Client letter, formal brief, formal prose | Written spec |
| Essay, blog, anything >400 words of prose | Written spec → "Long-form register" section |
| **Reader-facing artifact** (proposal, deck, landing page, one-pager, HTML doc) | **COPY-RULES + written spec.** This is the register nobody routes correctly — artifact copy is READ, so it gets the 5th-grade rules AND the written register. |

## Step 2 — The mechanical passes, in order

1. **First person.** Every "we/our/us" is a bug unless it's company-vs-vendor or Cody-and-reader. Anchor WHO is talking before any war story (COPY-RULES #14). Scan, rewrite to "I".
2. **5th grade.** Short sentences, common words, one idea each. Translate every coder word into the reader's word with an example (COPY-RULES #15): "instrument" → "put a meter on", "attributed" → "traced to the booking", "annualized" → "a year's worth". Sit in the reader's chair: a small-business owner has jobs, quotes, crews, customers — never deploys or pipelines.
3. **Strike-list scrub, then the positive twin.** Run the grep in `references/checklist.md` against the file. **Then fix each hit with the rule's `→ Write instead` line, not with a synonym.** The grep is the check; the twin is the rewrite. For an em dash: comma, colon, or full stop. For "quietly": say who was not told. Feeding a model only the banned list makes it guess what fills the hole, and it guesses a synonym, which is the same tell wearing a hat (`standards/human-grade-ai-prose.md`, Move 2). Target: zero em-dashes, zero semicolons, zero strike-list words. "quietly"/"silently" are banned in ANY construction, and synonym swaps ("behind the scenes", "under the radar") are the same tell — rewrite the sentence without the adverb.
4. **Receipts.** Every claim points at a real number from a real event, or it comes out (COPY-RULES #7). Estimates show their math and say they're estimates. Nothing from the never-pitch list.
5. **Rhythm.** Answer first, then reasons. Commas for pace, CAPS on one load-bearing word, bold the key noun. At most ONE dry deflating beat per section, delivered flat, never announced. One aphorism landing per major section, max.
6. **Provenance gate (§0).** For every distinctive construction you wrote (openers, closers, labels, signature turns), grep the corpus. Zero hits on a distinctive construction → rewrite it from something attested. "At your service," is his owned close for client letters; use it there and nowhere casual.
7. **Rulebook framing.** Each section tells the reader what it is and what to do with it before any list hits them (COPY-RULES #4). Front door uses zero insider vocabulary (COPY-RULES #17).
8. **Cold read.** Reader-facing copy gets a zero-context agent asking one thing: "where do you have to assume something you weren't told?" Fix everything it catches. Mandatory for anything a client or stranger will read (COPY-RULES #16); skippable only for internal notes.

## Step 3 — Ship and report

Rewrite in place (Edit/Write the file) or in chat if no file exists. Report what changed by CLASS (person, grade-level, strikes, receipts, rhythm, provenance), not line by line. If HTML, `open` it in the browser after.

## Output format

```
/cody pass: <file or surface> · register: <which>
person: <n> we→I · grade: <n> sentences split, <n> coder words translated
strikes: <n> removed (list the words) · em-dashes: <n> → 0
receipts: <kept/cut> · provenance: <n> constructions checked, <n> rewritten
cold read: <ran/skipped + why> · <catches fixed>
```

## Gotchas

- **You will be tempted to sand off the humor while professionalizing.** Don't. The funny is the thing you protect — it just moves from "lol" into sentence structure: flat understatement, absurd played straight, the deflating aside. A polite stranger is a failed rewrite.
- **You will be tempted to keep one nice em-dash because the sentence reads well.** Don't. It's his #1 named AI tell. Comma, colon, period, or CAPS. Zero is the number.
- **You will be tempted to swap a banned word for its synonym.** Don't. "Silently failed" → "failed without telling anyone", not "discreetly failed". The adverb pattern is the tell, not the specific word.
- **You will be tempted to fake his texture with typos, profanity, or "lol".** Don't. Real errors are never tastefully placed. Brevity and fragments are the texture that transfers; clean spelling, casual rhythm.
- **You will be tempted to lift a line from the specs or corpus because it's attested.** Don't. Verbatim reuse across drafts is the parroting failure (the "Heya" incident). Match the MOVE, write the words fresh. The gate checks constructions you invented; it is not a phrasebook.
- **You will be tempted to write "we" because the work was genuinely collaborative.** Don't. The agents and tools behind the work are internal. The reader sees one human. "I fixed it."
- **You will be tempted to stack two deflation gags or two CAPS words in one passage because they're each working.** Don't. Density is the AI tell. The corpus spaces them; ration to one per section.
- **You will be tempted to skip the cold read because the copy seems obviously clear.** Don't. The writer literally cannot see their own buried assumptions — that's the whole reason the gate exists. Dispatch the fresh agent.
- **You will be tempted to run the casual register on a client letter or the letter register on a Slack message.** Route first, write second. Same person, different volume — the Professional Dial is the knob, and artifact copy is its own row.
- **You will be tempted to open a section with a label: "Dates that matter:", "One more:", "Next steps:", "Key dates:", "The tells:".** Don't. That's an announcer label: a few words and a colon that name what's coming instead of saying it. It's your outline left in the message. The reader came for a person and got a form, and the lead-in loses its one real job: telling them why you're asking and how to take it. Cody, 2026-12-15, on a reply to a client's owner about changing how his sales reps are paid: "Dates that matter" was "AI sloppy", and he rewrote "One more: what's the buy-in like from your reps?" as "Out of curiosity... what's the buy-in like from your reps?" His lead-in says he's curious, not grading, on the touchiest question in the email. The label made it item five on a checklist. **Write instead:** dates and facts as plain sentences, and a lead-in that carries your reason or your tone, the way you'd say it across a table. A lead-in to a list is fine when it's a sentence said to a person: he kept "Two things I need from you by Friday 12/18:" and wrote "Deals now change hands on their own:". Short bold labels inside list items are fine. `email/scripts/label-check.py <file>` flags the label shape, and `email/scripts/gate.sh` runs it.
- **You will be tempted to say a metaphor is "making it faster."** The bar is COPY-RULES #2: a metaphor lives only if the idea lands FASTER with it than without it. One per artifact is usually the ceiling.
