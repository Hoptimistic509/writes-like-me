---
title: "Copy Rules — binding standard for AI-written, human-facing copy"
type: standard
owner: cody
status: active
last_reviewed: 2026-09-02
review_cadence: 60
audience: [ops, founder, agents]
---

# Copy Rules

> **Canonical.** This is the binding standard for ANY copy an AI writes that a human outside the building will read: client messages, result pages, emails, nurture sequences, lead magnets, decks, dashboards, published artifacts. It was distilled 2026-06-10 during a copy audit of a customer-facing readiness quiz and its result pages (see Provenance). Skills that produce shared copy reference this file; sessions producing shared copy read it first.
>
> **Generation-side companion (added 2026-09-02):** [human-grade-ai-prose.md](human-grade-ai-prose.md) covers the step BEFORE these rules apply: which model drafts, in what pipeline shape. 🔴 It names a defect in THIS file: rule 5 is a strike list, and vendor guidance says a prohibition is the weak form of an instruction. Every hard rule here needs a positive twin ("use a comma, colon or full stop" beside "no em-dashes"). The prohibition stays as the scanner's input; the instruction is what the drafting model gets.
>
> Sibling standard: [voice-spec.md](voice-spec.md) (ghostwriting AS Cody, narrower and voice-specific). Other private standards stack on top of this file (a client-support response SOP that adds resolution sequencing, a selling-copy playbook that covers where the words come from, pricing-page wording, and testing on sales over clicks). They never override it.

## How to read these rules (two audiences, added 2026-09-02)

Every rule below has two jobs and two readers, and they need opposite grammar.

**The prohibition is for the scanner and the human check.** "No em dashes" is what a grep, a copy-scanning script, and a person re-reading a draft can act on. It stays exactly as written. It is the gate.

**The positive twin is for the model doing the drafting.** Anthropic's own prompting guidance is explicit that a prohibition is the weak form of an instruction: instead of "do not use markdown in your response," say "your response should be composed of smoothly flowing prose paragraphs." OpenAI conceded the same thing by shipping a patch, because telling ChatGPT not to use em-dashes did nothing until they fixed it at the model level. A banned-word list tells the model what hole to avoid and leaves it to guess what goes in the hole. It usually guesses a synonym, which is the same tell wearing a hat.

So each rule below now carries a **→ Write instead** line. When you are *drafting*, the arrow line is the instruction you give the model. When you are *checking*, the bold rule is the test you apply. Never hand a model only the strike list and expect good prose out of it.

Two mechanical companions from the same guidance, both cheap and both proven: strip markdown out of your prompt when the output should be prose, because markdown in the prompt produces markdown in the output; and give the drafting model an explicit instruction to be concise, because current models run long by default.

Full reasoning and evidence: [human-grade-ai-prose.md](human-grade-ai-prose.md).

## The rules

**1. Write for a 5th grader, without talking down.** Short sentences. Common words. Complete sentences, never fragments. If a reader has to slow down to decode a line, the line failed. This is respect, not dumbing down.
→ **Write instead:** one idea per sentence, around fifteen words, in the words a customer would use out loud. Read it at speaking pace; where you run out of breath, start a new sentence.

**2. Zero clever.** Clarity always beats style. A metaphor is allowed only when it makes the idea faster to get (the drawing of a house that will fall down). If the metaphor is decoration, cut it.
→ **Write instead:** say the plain thing first. Earn a metaphor only when the plain version takes longer to understand than the picture does.

**3. Ink is free, so teach.** No bumper stickers. Every entry carries the full lesson: the rule, why it is true, the real story behind it, and what to do instead. The test: after one read, could the reader explain it to someone else? If not, it is too short.
→ **Write instead:** for every claim, give the rule, the reason it is true, the thing that actually happened, and the move to make next. Four beats, in that order.

**4. Rulebook framing on every section.** Before a reader meets a list or a block, tell them three things, the way a board game rulebook would: what this section is, how it relates to the other sections, and what to do with it. Never a tagline fragment.
→ **Write instead:** open every section with a sentence naming what it is, a sentence placing it against the other sections, and a sentence saying what to do with it.

**5. The strike list.** No em dashes. No semicolons. Never: "honestly," "to be honest," any "honest X" framing, "quietly," "silently," "seamless," "elevate," "delve," "dive in," "failed silently," "take the wheel," "I hope this finds you well," "unlock," "game-changer," "leverage" as a verb. These are words AI overuses; a sharp reader smells a robot. Cody's framing: like a great song on the radio, they start to suck purely from frequency.
→ **Write instead:** for an em dash, use a comma, a colon, or a full stop. For a semicolon, use two sentences. For "quietly" or "silently," say who was not told: "it failed and nobody got an alert." For "seamless," "unlock," "elevate," "game-changer," name the specific thing that happens: "the quote lands in the accounting system without anyone retyping it." For "leverage" as a verb, use "use." For "I hope this finds you well," open on the reason you are writing. 🔴 A synonym is not a fix. "Behind the scenes" and "under the radar" are the same tell as "quietly." Rewrite the sentence so the adverb has no job to do.

**6. Sit in the reader's chair.** A contractor (or whatever your reader does for a living) does not "ship," "deploy," or have "clients with versions." They have jobs, quotes, invoices, crews, and customers. Every line gets the test: would the owner of a mid-sized shop in that line of work nod, or squint? Advice that only makes sense from the vendor's seat gets translated or cut.
→ **Write instead:** use the reader's nouns. Jobs, quotes, invoices, crews, customers, change orders. If a word only exists inside my company, translate it and show one example of the thing it names.

**7. Receipts, not theory.** Real numbers from real events: hundreds of doubled records, thousands of dollars in credits, six days to find the damage. The story is the proof. If we cannot point at the thing that happened, we do not say it.
→ **Write instead:** attach a number and the event it came from to every claim. If the number is an estimate, show the arithmetic and say it is an estimate.

**8. Check negative examples against our own shelf.** Never name something my company sells as a thing not to buy. If my company builds scheduling apps and dashboards, neither of those can be the punching bag. Safe targets are categories we do not sell. When no category is safe, name the failure pattern instead.
→ **Write instead:** when you need something to push against, name the failure pattern rather than a product category: "a quote that gets typed three times" instead of "estimating software." Check the target against what we sell before it ships.

**9. State your house doctrine the same way every time.** Every business has one belief its copy keeps returning to. Mine is about tools: keep the tools that work, and never tell people to buy, switch, or shop their way into AI. The thing they are missing is never a tool. It is clean, connected data underneath the tools they already have. Every tool-related line I write points there. Write yours down once, and make every line on that topic agree with it.
→ **Write instead:** name the doctrine in one sentence a reader could repeat. Mine is "Keep the tools you have and connect them." Every sentence on the topic should be able to end that way.

**10. One lesson per entry.** No two entries teaching the same thing in different costumes. When two rules feel close, each one states its own distinct angle.
→ **Write instead:** give each entry its own distinct angle, and say in one clause how it differs from its nearest neighbour.

**11. Never shame.** A low score, a beginner question, a mistake: framed as the start of the climb, never a failing grade. Stewardship voice. Warm, direct, on the reader's side.
→ **Write instead:** frame every gap as the next rung. "Here is where you are, here is the one move that lifts it." Warm, direct, on the reader's side.

**12. Cody quotes stay verbatim only when already plain.** "Don't go buy AI tools" goes in as is. Anything that needs decoding gets rewritten plain, without quote marks.
→ **Write instead:** keep the quote when it is already plain. When it is not, rewrite it plain in your own words and drop the quote marks.

**13. House separation.** If you publish under more than one brand or project, their materials never mention each other, and shared source material is kept out of product-facing copy.
→ **Write instead:** keep each house self-contained. Each brand's copy stands on its own examples.

**14. No hollow "we."** Every war story and receipt is anchored in a real, first-person narrator with enough identity and stakes that an outsider knows who is talking and why it counts. An unanchored "we did X" reads as a private debrief overheard, and the credibility it was supposed to build evaporates. Establish who is speaking before the stories start. (Caught 2026-06-11 by a zero-context cold read: the dominant failure was "we/us/ours" with no owner.)
→ **Write instead:** name the narrator once, early, with a stake attached. "I ran the reconciliation" beats "we ran the reconciliation." Where the company genuinely acted against an outside vendor, "we" survives; everywhere else it is "I."

**15. Translate every coder word into the reader's word, with an example.** "Script," "command," "schema," "tokens," "empty test," "raw IDs," "firing zero times," "routine" all assume a developer's mental model the reader does not have. If a line needs a coder to parse it, it failed. (Same cold read: the second failure was technical concepts used as if the reader already had the picture.)
→ **Write instead:** name the real-world thing, then show one concrete instance. "Schema" becomes "the shape of your data, meaning which columns exist and what goes in them." "Firing zero times" becomes "it never ran once all month."

**16. The cold-read gate is mandatory.** AI inherits the author's full context and will assume the reader shares it, so the writer, human or AI, cannot see its own buried assumptions. Every piece of copy gets read by a fresh agent with ZERO context before it ships, asked one thing: "where do you have to assume something you weren't told?" Anything that needs the backstory to make sense gets rewritten until it stands alone. This is not optional polish. It is the only reliable cure for the assumption problem, because the person who wrote it cannot perform it on themselves.
→ **Write instead:** dispatch the zero-context reader and fix every catch. Budget for it as a step, not as a nicety.

**17. The front door uses zero insider vocabulary.** Cody, 2026-06-12: "'eleven rungs' with no intro makes no sense. Don't infer they came here because they heard about my ladder." The first page a stranger hits assumes they know nothing: not the ladder, not the rungs, not any name we invented. Naming-it-then-explaining-it is still too much for the front door. Interior pages may use the house vocabulary because they are where it gets taught.
→ **Write instead:** open the front door on the reader's own problem in the reader's own words. Save every invented name for the interior pages that teach it.

> **Rules 14 to 17 provenance (added 2026-09-02).** These four were living only in a separate copy doc for one of Cody's other publishing projects, which the main voice skill depended on for client-facing work. That doc was not synced across machines and was not under this file's review cadence. The rules are craft-generic, so they are now canonical HERE. Rules 1 to 13 keep their numbers so every existing citation still resolves.

## Who reads this, every time

Any session, agent role, or pipeline stage producing copy a human outside the building will read. By kind:

- **Client comms skills:** replies, support responses, meeting recaps (`skills/slackrecap`), email recaps, meeting prep, and anything drafted under Cody's name (`skills/email`, `skills/slacksend`, `skills/cody`)
- **Artifact/design skills:** design, prototyping and copy-scrubbing skills, **and any page published with an artifact tool that a client will read**, which is the same surface even when no skill was invoked
- **Rubric skills:** polish and content-judge skills carry these rules as grading lenses
- **Reading-level skill:** a "explain it like I'm five" skill (sibling method; this file is the standard it serves)
- **Content lanes:** the blog, newsletter, curriculum and client-letter writers
- **Code-embedded copy:** any app that ships narration prompts, next-move libraries or nurture sequences. The rules are baked into its model prompts and its test lexicon; changes there cite this file.

## Enforcement

Rules enforced by memory are already failing. The mechanical layers:

1. Skill files above carry a binding pointer to this standard (added 2026-06-10).
2. App tests grep for strike-list words in curated copy.
3. The assistant's memory carries the cringe register and the rulebook-framing rule; both point here. For outbound Slack and Gmail, `hooks/banned-words-gate.py` and `hooks/slack-send-gate.py` enforce the strike list at send time.
4. Audit move for any new artifact: grep for em/en dashes, the strike-list words, and cross-house mentions before shipping. **In HTML, grep the entity forms too.** A sweep for the literal `—` character returns clean on a page that is full of `&mdash;`, which renders as an em dash to the reader. Strip tags first, or search for `&mdash;`/`&ndash;` alongside the raw characters. (Caught 2026-09-01, after a client-facing audit page shipped with 21 entity-form em dashes and a zero-hit grep.)

## Revision 2026-09-02: positive twins

Every rule gained a **→ Write instead** line, and the "How to read these rules" block above explains why. The prohibitions are unchanged and still binding; nothing was removed. The change is additive and exists because a research pass found that this file was written entirely in the grammar vendors describe as the weak instruction form. Playbook: `standards/human-grade-ai-prose.md`.

The same research settles two things worth knowing here: reader-facing prose should be drafted on the Claude Opus line (lowest tell-density and highest rated quality on the only board scoring both), and that choice makes rule 5's em-dash line MORE important rather than less, because Claude is the one model family measured using more em dashes than human writers.

## Provenance

Distilled 2026-06-10 across a build of client dashboards, copy libraries and a customer-facing quiz. Primary sources: Cody's live direction in-session (5th-grade + learning test, rulebook framing, persona audit, strike-list expansion), the 2026-05-11 voice interview (em-dash and AI-ism register), and the copy audits applied to four artifacts. Earlier, narrower spec: `voice-spec.md`.
