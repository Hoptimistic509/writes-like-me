# writes-like-me

This is how I get AI to (mostly) sound like me when it drafts my emails and Slack messages.

I'm Cody. I run a small software company. My agents draft most of what I send, and I read every draft before it goes out. I still edit most of them, and most of those edits take 30 seconds to 2 minutes. This repo is how I got there.

I built it for Claude Code. The ideas work with any agent that can read files and follow rules.

## How it works

It is a loop with five steps. Each time around, the drafts get closer to what I would have written.

<img src="docs/how-i-get-ai-to-sound-like-me.webp" alt="A hand-drawn loop of five steps: 1. I feed it my real writing. 2. Rules, not vibes. 3. It drafts. 4. I edit, then send. 5. It compares and learns. A line from step 5 back to step 2 reads: same edit twice = new rule." width="480">

1. **I feed it my real writing.** Emails I typed myself, blog posts and my text messages. Meeting transcripts help less, because I don't talk the way I write. This is my phrase bank.
2. **I give it rules, not vibes.** "Sound like me" is a vibe. "You can't use a phrase I haven't typed myself" is a rule. The agent follows rules well, so I gave it more of them.
3. **I ban the slop by name.** I keep a list of the phrases AI overuses. A script checks every draft against that list before I see it.
4. **It only drafts.** The agent stages a draft. I read it, fix it and send it myself.
5. **I tell it what I sent.** I say "sent," and the agent compares its draft to the message that went out. Each edit I made gets written down. When I make the same kind of edit twice, it becomes a standing rule.

My email skill has 28 standing rules so far. Every one came from my own edits.

## What is in here

Each folder is one part of the loop. Start with `skills/cody`, because the other skills call it.

| Folder | What it is |
|---|---|
| `skills/cody` | The voice pass. It rewrites any draft using the rules in `standards`. |
| `skills/email` | Drafts email into Gmail Drafts, checks it, and learns from what I send. |
| `skills/slacksend` | Does the same for Slack messages. |
| `skills/slackrecap` | Writes a meeting recap for a Slack channel. |
| `standards` | The rules themselves: how I write, what I never say, and what to write instead. |
| `voice-corpus` | How to build your own phrase bank. Mine stays private, because it is my real messages. |
| `tools/mail` | A small Gmail tool that searches, reads and stages drafts. |
| `hooks` | Checks that stop a banned phrase or an unapproved Slack message from going out. |

The two `references/voice-lessons.md` files are where I would start reading. They are the rules my agents wrote from my edits, with the names taken out.

## If you want to try it

These files describe my voice, so they are a worked example. Here is what I would swap out to make a copy sound like someone else.

1. **Where the skills go.** The `skills` folders sit in `~/.claude/skills`.
2. **Where the rules go.** `standards` and `voice-corpus` sit in the folder where I keep my notes. `KNOWLEDGE_BASE` points at that folder.
3. **The phrase bank.** Mine is my real messages, so it stays private. `voice-corpus/README.md` shows how I built it.
4. **The voice specs.** `standards/voice-spec.md` and `standards/voice-conversational-spec.md` describe how I write. The layout carries over. The habits are mine.
5. **The lessons.** Both `voice-lessons.md` files hold my edits. A fresh copy starts with the headings and nothing under them, and the agent fills them in.
6. **The private folder.** `PRIVATE_NOTES` points at a folder that never leaves my computer. The draft and sent pairs are saved there.
7. **The mail tool.** `tools/mail` runs on my own Gmail login. Its README has the steps.

After that the loop is the same as mine: ask for an email, edit the draft, send it, and say "sent."

## Names and details

I took out company names, client names and people's names before publishing. Where you see `[your-company]` or "a client," a real name used to be there. The dates and the lessons are real.
