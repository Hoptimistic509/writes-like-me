---
title: "Human-grade AI prose — the playbook"
type: playbook
date: 2026-09-02
owner: cody
status: active
last_reviewed: 2026-09-02
review_cadence: 90
audience: [ops, founder]
description: "How to get copy that reads human on the first pass: no writer model, no second model, one frontier model split by stage with the human owning the outline, rules written as instructions, scrub as the gate."
---

# Human-grade AI prose

**The decision this answers:** Cody asked whether to add a writer model or a frontier-decides / writer-drafts pipeline. The answer is no to both, and the answer is not "nothing changes." Four things change, and none of them is a new tool. (The underlying research was done in a separate evidence file that is not published here; the conclusions are restated below.)

**The one-line answer:** there is no model to buy, because the model with the fewest AI tells is already the model with the best prose. What separates AI output from human copy is who does the thinking before the model runs, and whether the house rules are written as instructions or as a list of banned words.

---

## The mental model (read once, it reorders the rest)

Three jobs, three owners. Collapsing any two is where AI copy goes wrong.

| Stage | Owner | What it produces |
|---|---|---|
| **Think**: thesis, argument, what this says and to whom | **The human.** Not delegable. | An outline with the argument already in it |
| **Draft**: words on the page from that outline | **One frontier model**, rules and examples loaded | Prose, section by section, critiqued at each stage |
| **Gate**: does this ship under our name | **The scanner, then a person** | A pass/fail, not a rewrite |

The evidence for this shape is six independent shops and writers (Ahrefs, Every, Parrott, Uchoa, Whittemore, Willison) and none of them uses a second model for prose. My company already owns the draft layer and the gate layer. **The think layer is the one that is currently getting skipped**, and it is the only one a model cannot take over, which is exactly why skipping it shows.

---

## The four moves

### Move 1: Route reader-facing prose to Claude Opus 5, and re-check it every release
**Verb-first:** set Opus 5 as the default drafting model for any copy a human outside the building will read, and note the reason in the standard so the next person does not re-litigate it.

On the only board that scores tell-density and quality together, Opus 5 leads both at once (Elo 2116, slop 6.59; the next-best slop score is 9.70). That co-location is the whole reason a two-model split has nothing to split. Two conditions travel with this:

- **The evidence is fiction-register, one judge, and the judge was a Claude model.** Treat the routing rule as provisional until Move 4 confirms it on business prose.
- **Claude is the one family that over-uses em-dashes relative to human writers** (Economist corpus study, 2026-07-30). This is Cody's most-named tell. Routing to Opus 5 makes the mechanical scrub more necessary, not less. Anyone who reads "route to the lowest-slop model" as "we can relax the em-dash rule" has inverted the finding.

**Do not** add a second model, a humanizer pass, or a rewrite-with-a-different-model stage. Zero shippers do this and the one purpose-built writer model was independently tested and reads worse.

### Move 2: Rewrite the house copy rules from prohibitions into instructions
**Verb-first:** convert the strike lists in `standards/copy-rules.md`, `standards/voice-spec.md` and any copy-scrubbing catalog from "never do X" into "do Y instead," keeping the banned list as the *scanner's* input rather than the *writer's* instruction.

This is the one defect the research found inside the house rules rather than outside them. Anthropic's own guidance is explicit that negative instructions are the weak form: instead of "do not use markdown," say "your response should be composed of smoothly flowing prose paragraphs." OpenAI conceded the same thing by shipping a fix, because telling ChatGPT not to use em-dashes did nothing until they patched it.

The rules were almost entirely negative. Rule 5 of the copy standard is eleven banned words and two banned punctuation marks. A scrub catalog of 30 named tells has the same shape. **Each one needs its positive twin**: not "no em-dashes" but "use a comma, a colon, or a full stop"; not "no significance inflation" but "state the stake as a number or cut the sentence." The prohibition stays, because the scanner needs it. The instruction is what the drafting model gets.

Two supporting details from the same guidance, both cheap: strip markdown from prompts when the output should be prose, because markdown in equals markdown out; and give Opus 5 an explicit conciseness instruction, because it runs long by default. That second one is a maxim from the seed podcast, confirmed by the vendor.

### Move 3: Make the outline a human artifact, and move the checks upstream
**Verb-first:** for any artifact over roughly 400 words, require a human-written outline carrying the actual argument before any drafting call, and run the tell checks at outline and section level rather than once at the end.

The failure this prevents is the one the seed podcast diagnosed and every shipper independently confirms: an AI-written op-ed reads lazy because the thinking was outsourced along with the typing, and readers infer the second from the first. Parrott runs critic passes "at outline stage, section-by-section during drafting, full draft review, and final pass." Law restarts "from the last stage that meets quality criteria." Willison's line is the strictest and the clearest: if it carries opinions or an "I," he wrote it.

This is mostly a sequencing change to skills that already exist. The voice skill, the scrub skill and the Slack skill run at the end. The checks they run are the right checks. They should also fire on the outline, where a fix costs one line instead of a rewrite.

### Move 4: Close the business-register gap in-house, because nobody else will
**Verb-first:** run Paech's open slop-score tooling over 20 to 30 of your shipped drafts across registers (client letter, proposal, landing page, Slack), score the same prompts on Opus 5 against Sonnet 5, and keep the result as the house number.

Every measurement in this research is from fiction prompts. Business writing is not fiction. The tooling is open, runs locally, needs no new runtime, and you already have both a corpus and a scanner counting tells. This converts Move 1 from a provisional routing rule into a verified one, and it produces the only business-register number on the subject that anyone has.

Pair it with a blind read: same brief, drafted by Opus 5 and by Sonnet 5, tells counted by the scanner, quality judged by a person who does not know which is which. Nobody has published this. You can have it in an afternoon.

---

## What NOT to do

- **Do not add a detector gate.** A detector score is a smoke alarm, not a target. Evasion is one turn's work, corroborated three ways, and the one model built to beat the detector reads worse than the frontier. Use a score to decide whether to look at a draft. Never optimize toward it.
- **Do not quote the 61% false-positive figure.** It is from 2023, on a two-generations-old detector class, against non-native English writers. Modern Pangram sits at or under 0.5% on general human text. Getting this wrong in a client conversation would be embarrassing and is easy to avoid.
- **Do not stand up a sampler or a fine-tune.** The interventions with real measured effect (antislop, FTPO, min-p) all need self-hosted inference. Parked. Un-park only if you run your own endpoint for some other reason.
- **Do not route long copy to Kimi on its short-form reputation.** The one practitioner running it in production reports drift and self-repetition past roughly 300 words.

---

## Who acts

- **The writer / founder:** nothing to decide. This is execution against a north star already set ("human copy style and quality, no AI slop, all the time"). The result is what gets seen, not a menu.
- **The copy-standard owner:** Move 2, the positive-twin rewrite. The copy standard was past its 60-day review cadence anyway, so this rides along with a review that was already owed.
- **Content-lane agents:** consumers. They inherit Moves 1 and 3 as defaults; no action of their own.
- **Whoever runs the next artifact build:** Move 3, outline-first, as a working change rather than a project.
- **A research agent or a session:** Move 4, the in-house measurement. Half a day, no dependencies.

## Success looks like

- **30 days:** the copy standard carries a positive twin for every hard rule; Opus 5 is the documented default for reader-facing drafting with the em-dash caveat written next to it; one artifact has shipped outline-first with checks at each stage.
- **90 days:** you have your own business-register slop numbers and a blind read behind the routing choice; the scrub is catching fewer tells per draft than it does today, which is the actual measure that the upstream changes worked.

## Rollback if this is wrong

Everything here is revisable text and config. If Move 1 is wrong, the in-house measurement in Move 4 is what proves it, and the routing line changes back in one edit. If Move 2 produces vaguer copy rather than better copy, the prohibitions never left (they are still the scanner's input), so reverting is deleting the positive twins. The one genuinely irreversible thing in this space is shipping AI-obvious copy to a client under your own name, which is the risk all four moves exist to reduce.
