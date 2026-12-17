# writes-like-me

How I get AI to (mostly) sound like me.

<img src="docs/how-i-get-ai-to-sound-like-me.webp" alt="A hand-drawn loop of five steps: 1. I feed it my real writing. 2. Rules, not vibes. 3. It drafts. 4. I edit, then send. 5. It compares and learns. A line from step 5 back to step 2 reads: same edit twice = new rule." width="480">

I give it access to as many examples of my voice as I can - meeting transcripts work but aren't as good as emails I've written myself, blogs, or (and most people skip this one) my imessages!

Instead of loose and open ended instructions like "I want you to read all this and make sure you sound like me" I give GATE (or "hook") instructions where I say: "You are not allowed to use a phrase that I haven't typed myself from this bank before submitting" and then I also have a "gotcha" section of "these are all the AI sloppy phrases you are never allowed to say".

The program (yeah I know hard to believe AI is just a program sometimes) is very good at following RULES instead of "vibes". So I give it more rules.

I'll admit: I'm still only letting it get to 95% of the way there. I still have my agents post things as draft only, and then I go in manually review, edit if necessary (probably still editing 85% of what's drafted... but a 30s - 2 min edit most the time).

AND THEN. Biggest part: I go back and tell my agent(s) that did the writing that I've sent whatever they've drafted.

Who then are trained to compare their draft to what I actually sent, and make rules based on the edits (i.e., if I make the same type of edit twice, it becomes a standing rule).

My email agent has 28 of those standing rules so far.

## What's in here

I built this for Claude Code.

| Folder | What it is |
|---|---|
| `skills/cody` | The voice pass. It rewrites a draft using the rules in `standards`. The other skills call it. |
| `skills/email` | Drafts an email into Gmail Drafts, checks it, and learns from what I sent. |
| `skills/slacksend` | Does the same for Slack messages. |
| `skills/slackrecap` | Writes a meeting recap for a Slack channel. |
| `standards` | The rules: how I write, the phrases I never say, and what to write in their place. |
| `voice-corpus` | How I built my phrase bank. The bank itself is my real messages, so I kept it private. |
| `tools/mail` | A small Gmail tool that searches, reads and stages drafts. |
| `hooks` | The gates. They stop a banned phrase or an unapproved Slack message before it goes out. |

The two `references/voice-lessons.md` files are the rules my agents made from my edits.

## If you want to try it

Everything in here is tuned to my voice. These are the parts I'd swap to make it sound like someone else.

1. The `skills` folders go in `~/.claude/skills`.
2. `standards` and `voice-corpus` go in the folder where I keep my notes. `KNOWLEDGE_BASE` points at that folder.
3. The phrase bank. `voice-corpus/README.md` shows how I built mine.
4. `standards/voice-spec.md` and `standards/voice-conversational-spec.md` describe how I write.
5. Both `voice-lessons.md` files hold my edits. A fresh copy keeps the headings and starts empty.
6. `PRIVATE_NOTES` points at a folder that stays on my computer. Each draft is saved there next to what I sent.
7. `tools/mail` runs on my own Gmail login. Its README has the steps.

## Names

I took out company names, client names and people's names before posting this. Where you see `[your-company]` or "a client," a real name used to be there.
