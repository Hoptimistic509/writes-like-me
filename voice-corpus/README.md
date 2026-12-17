---
title: "Voice corpora — the provenance-gate whitelists"
type: reference
owner: cody
status: active
last_reviewed: 2026-08-26
audience: [agents]
description: "How to build your own phrase bank from your sent email, chat and texts, and how the voice skills use it as an allowlist (the phrase-provenance gate)."
---

# Voice corpora

**The real corpus files are not published in this repo.** They are made of Cody's actual sent messages, and even scrubbed, they belong to him and the people he wrote to. This README explains the idea and the file format so you can build your own from your own writing.

## What the corpus is for

The skills in this repo include a **phrase-provenance gate** (see `standards/voice-conversational-spec.md` §0). Any skill writing in your voice greps a candidate phrase against your corpus before shipping. Zero hits on a distinctive construction (an opener, closer, label or signature turn) means the model invented it. Rewrite it from something you have actually said. In other words, your corpus is an **allowlist**: a draft in your voice may only use distinctive phrasings you have attested. Ordinary connective words ("and", "tested") are not policed; the gate targets the constructions where AI-isms hide.

## The two files per person

| File | What it is | Register | Format |
|---|---|---|---|
| `my-work-chat.txt` | Your authentic professional chat messages (client or team Slack, for example), secrets stripped, other people's names replaced with `[name]` | Professional | Full sentences, one message per line, so it is greppable for a phrase of any length |
| `my-texts.txt` | A phrase-frequency index from your text messages: 2 to 5 word n-grams that appear at least 3 times | Casual | `phrase<TAB>count`, one per line. A whitelist, NOT readable as conversations |

Cody's own versions were about 1,000 chat messages and about 5,000 phrase entries drawn from roughly 12,500 texts. Yours can be smaller. A few hundred messages is enough to catch most inventions.

If you also write email, add a third file the same way as the chat file (sent mail, quoted replies and signatures stripped). The email skill in this repo shows how sent drafts can be diffed against what you actually sent to learn your edits.

## How to build your own

1. **Collect** from sources you own: your sent email (export from your mail provider, or use `tools/mail` in this repo to search your Sent folder), your chat messages (your workspace's export, or a token that can read your own messages), and your text messages (on a Mac, the local Messages database; on a phone, an export tool).
2. **Filter out anything an AI wrote.** Drop messages with em-dashes, the strike-list words in `standards/copy-rules.md`, or a structured-reply template. You want your typing, not your assistant's.
3. **Scrub, in a scratch folder first.** Remove passwords, codes, phone numbers, email addresses, URLs that carry ids, and other people's names. Verify with greps that must return zero: emails, runs of four or more digits, `password` followed by `:` or `=`, phone patterns, names.
4. **Build the n-gram index for texts.** Count every 2 to 5 word phrase, keep those at or above your frequency cutoff (3 works for thousands of texts, 2 for a smaller corpus), write `phrase<TAB>count`. High-frequency phrasings are the voice signal; one-off private details are low-frequency and fall under the cutoff. Strip names even at the n-gram level.
5. **Put the clean files** where your skills expect them (the docs use `~/[your-knowledge-base]/voice-corpus/`).

Keep raw personal texts out of anything that syncs or publishes. Keep them local-only and use the phrase index as the shareable form.

## How the gate uses it

```bash
V=~/[your-knowledge-base]/voice-corpus

# Run before shipping any non-verbatim draft in your voice
grep -ci "candidate phrase" "$V/my-work-chat.txt" "$V/my-texts.txt"
```

`grep -ci` counts LINES. Use it for the zero/nonzero pass-fail only; any number you report (a frequency claim) should come from `grep -oi ... | wc -l`.

Curly versus straight apostrophes matter: if your corpus mixes them, normalize first (`sed "s/’/'/g" file | grep -ci "phrase"`), or a naive grep under-counts your own attested language.

A phrase that returns 0 in the phrase index but more than 0 in the sentence file was used exactly once. Treat it as attested but never make it a template.

## Refresh

Re-derive when your voice drifts or the corpus goes stale: pull a fresh sample, re-run the filter, scrub and n-gram build, overwrite the files.

🔴 **Scrub in a local scratch folder first, verify zero secrets, THEN move the clean files into place.** Never write an unscrubbed corpus straight into a folder that auto-syncs or auto-commits. Cody learned this on 2026-07-23: a credential reached a remote repository's history through a pre-scrub file written into a synced folder. Scrubbing afterward fixed the working tree, not the history.
