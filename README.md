# writes-like-me

This is the setup I use to get AI to draft my emails and Slack messages so they sound like me.

I'm Cody. I run a small software company. My agents draft most of what I send, and I read every draft before it goes out. Most of my edits take 30 seconds to 2 minutes. This repo is how I got there.

I built it for Claude Code. The ideas work with any agent that can read files and follow rules.

## How it works

It is a loop with five steps. Each time around, the drafts get closer to what I would have written.

1. **Feed it your real writing.** Emails you typed yourself, blog posts and your text messages. Meeting transcripts help less, because nobody talks the way they write. This becomes your phrase bank.
2. **Give it rules, not vibes.** "Sound like me" is a vibe. "You can't use a phrase I haven't typed myself" is a rule. The agent follows rules well, so I gave it more of them.
3. **Ban the slop by name.** I keep a list of the phrases AI overuses. A script checks every draft against that list before I see it.
4. **Drafts only.** The agent stages a draft. I read it, fix it and send it myself.
5. **Tell it what you sent.** I say "sent," and the agent compares its draft to the message that went out. Each edit I made gets written down. When I make the same kind of edit twice, it becomes a standing rule.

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

The two `references/voice-lessons.md` files are the most useful thing to read first. They are the rules my agents wrote from my edits, with the names taken out.

## How to make it yours

These files describe my voice, so treat them as a worked example. Your own writing goes in their place.

1. Copy the `skills` folders into `~/.claude/skills`.
2. Put `standards` and `voice-corpus` in the folder where you keep your notes. Set `KNOWLEDGE_BASE` to that folder.
3. Build your phrase bank. `voice-corpus/README.md` walks through it.
4. Rewrite `standards/voice-spec.md` and `standards/voice-conversational-spec.md` for how you write. Keep the layout and change the habits.
5. Empty both `voice-lessons.md` files, and keep their headings. Your agent fills them in from your edits.
6. Set `PRIVATE_NOTES` to a folder that never leaves your computer. The draft and sent pairs are saved there.
7. Set up `tools/mail` with your own Gmail login. Its README has the steps.

Then ask for an email, edit the draft, send it, and say "sent."

## Names and details

I took out company names, client names and people's names before publishing. Where you see `[your-company]` or "a client," a real name used to be there. The dates and the lessons are real.
