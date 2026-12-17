---
name: slackrecap
description: >-
  Use when the human operator says "/slackrecap", "recap the meeting", "write the slack recap", "post-meeting summary", "wrap this meeting up for slack", "write a recap for [meeting]", or any time they need a meeting recap for a client's Slack channel. Produces paste-ready standard-markdown output for Slack Connect channels where MCP drafts are usually blocked. Pulls personal meeting notes when substantive, otherwise leans on the transcription tool's summary + transcript. Looks up Slack IDs and the channel ID from a per-client stakeholders file you keep (`~/[your-knowledge-base]/clients/{slug}/stakeholders.md`). Do NOT trigger for internal-memory summaries, issue-tracker writeups, email drafts, or Canvas documents.
---

# Slackrecap: Meeting → paste-ready recap

Produces **one message**: the recap, with both to-do lists inside it.

> **Changed 2026-11-19 (Cody).** Three rulings from that day replace older text further down. Where they disagree, this block wins.
>
> 1. **One consolidated message. No thread replies.** "We can scrap the single thread ticket items, and just consolidate now that we don't use AT task management anymore." Our own to-dos go in the main recap as a `<OperatorFirstName>-to-do` list right under the client's list. No per-task thread blocks, no transcript timestamp links on tasks, no "Tasks" footer pointer.
> 2. **Stage it as a draft in the client channel through `/slacksend`.** "Can't you send it in the client slack channel that I'm in w/ personal slack token?" The `create-rich-draft.py` helper stages a real draft with native bullets and a real @mention in client channels that live in your own workspace. Print the body in chat too. Paste output is the fallback only when the helper returns `invalid_channel` (a channel in the client's own workspace). Staging is still a draft: he reads it and sends it himself.
> 3. **Opener and headings follow his edits** (`../slacksend/references/voice-lessons.md`, Watching 14): open on one plain thank-you with the person's @mention, no joke; name the client list `<ClientFirstName>-to-do`.
>
> The Zero-Lift Gate runs on the staged body. (That is a check the author runs on client-facing drafts: it blocks a body that asks the client to do work we could do ourselves. It is not in this repo; the rule it enforces is in `/slacksend` step 4b.) A client to-do list passes when each item needs something only the client has. It blocks a second question, so keep "decide whether..." items and multi-part asks out of the list.

## Why paste (not MCP draft)

Client channels are **almost always Slack Connect (externally shared)**. `slack_send_message_draft` returns `mcp_externally_shared_channel_restricted` on those — drafts aren't supported in Connect channels. Validated 2026-04-20 (tried a client channel, got the restriction error).

MCP draft is only viable for **internal channels** (e.g. `#dev-team`). Default to paste output; only attempt MCP draft if the human operator explicitly says "draft it in [internal channel name]" or the channel is obviously internal.

### The `@mention` paste problem

Paste into Slack's WYSIWYG composer does NOT resolve `<@U0XXXXXXXXX>` syntax — it renders as literal text with angle brackets.

**Do this:** Write `@Jamie` (plain text) in the paste output. Tell the human operator in your chat output that they need to retype the `@` in the composer so Slack's member-picker suggests the real user — then it becomes a resolved mention on send.

**Do NOT:** Write `<@U0XXXXXXXXX>` in paste output. It will show literal angle brackets when pasted.

## Source Priority (dynamic)

Personal notes (Granola or any notes app) are NOT automatically primary. They win only when the human operator actually typed substantive notes during the meeting (>3 lines of own typing, not the app's AI summary).

Decision rule:
1. **Personal notes are substantive** → notes = spine, the transcription summary fills gaps.
2. **Notes empty / AI-only / didn't sync** → the transcription tool's `get_summary` (Fireflies or similar) = spine, transcript fills gaps.
3. **Always pull all sources when practical** — the loser is still a cross-check source.

Tell the human operator which mode you used ("Source: transcript-only, notes hadn't synced") below the output.

## Slack Formatting (paste = standard markdown)

The human operator's Slack composer parses **standard markdown** on paste (validated 2026-04-20). Keep a short formatting reference of your own, for example `~/[your-knowledge-base]/reference/apis/slack-formatting.md`; the table below is the part this skill needs.

| Element | Syntax |
|---|---|
| Bold | `**text**` |
| Italic | `*text*` |
| Bullets | `•` (Unicode bullet — most reliable) |
| Links | `[label](url)` |
| Emoji | `:shortcode:` |
| Mentions | `@PlainName` (the human operator retypes `@` in composer to resolve) |
| Headings | none — use `**bold line**` + blank line |

## Cast of Characters Lookup

Every client has a stakeholders file, `~/[your-knowledge-base]/clients/{slug}/stakeholders.md` (a plain notes file you keep per client; it is not part of this repo), with:
- **Frontmatter** containing `source_channel: "#slug-name (CHANNEL_ID)"` — extract with regex `\((C[A-Z0-9]+)\)`. Channel ID stays useful even when not drafting via MCP.
- **Client-side table** with Slack IDs for client users.
- **Your-company-side table** with Slack IDs for your own colleagues.

Workflow:
1. Determine the client slug from the participant emails that are not on your own company's domain (e.g., `client@example.com` → `example-client`).
2. Read `~/[your-knowledge-base]/clients/{slug}/stakeholders.md`.
3. Map each meeting Speaker (NAME first, email second) to their entry.
4. Emails on your own domain = your side. Everything else = client side.
5. Use **first names** in the paste output (`@Jamie`, not the full name). The human operator retypes `@` in composer; Slack autocompletes.

**Shared-email detection (known trap):** Spouses/family share emails. A client's spouse sometimes joins on the owner's email address. Always match on the transcript's `Speakers:` NAME, not just email. If the name matches someone in the stakeholders file who is NOT the email owner, prefer the name match AND flag with a `!` note.

If a Speaker name isn't in the stakeholders file → ASK the human operator. Don't guess.

## Transcript Timestamp Deep-Links

Format: `https://app.fireflies.ai/view/{transcriptId}?t={seconds}`

Action items from `fireflies_get_summary` include timestamps as `(MM:SS)` or `(HH:MM:SS)`. Convert to total seconds.

## Steps

1. **Identify the meeting.** Transcript URL → use ID. Title/"last meeting" → `fireflies_search` with participant emails + date range, match by date. Multiple candidates → ASK.

2. **Pull sources in parallel:**
   - `mcp__claude_ai_Fireflies__fireflies_get_transcript` (Speakers + sentences — mine for witty moments)
   - `mcp__claude_ai_Fireflies__fireflies_get_summary` (pre-parsed `action_items` with owner + timestamp — do NOT re-derive from raw transcript)
   - `mcp__claude_ai_Granola__query_granola_meetings` or `get_meeting_transcript` (skip if the human operator is mid-conversation and waiting; note "notes not pulled this run" if so)

3. **Determine spine source** per the Source Priority rule.

4. **Use the transcript's `Speakers:` field only** — not `attendees`/`participants`. Invite list lies both ways.

5. **Load the stakeholders file for the client.** Build name→first-name map for both client side and your side. Flag any Speakers whose name isn't in the file.

6. **Apply shared-email detection.** For any Speaker, cross-check NAME vs EMAIL. If they point to different people in the stakeholders file, prefer name match and flag with `!`.

7. **Extract content into four buckets:**
   - **Decisions** = commitments ("we will X", "source of truth is Y")
   - **Resolutions** = live fixes/clarifications (root cause found, workaround agreed, demo that resolved confusion, fields added/filters removed during the call)
   - **Client Tasks** = items assigned to client-side people, with `@FirstName` inline (the human operator retypes `@` on paste)
   - **Your own tasks** = items assigned to your side (your company's email domain). They go in the main recap as a `<OperatorFirstName>-to-do` list, one short line each

8. **Conflicts between sources** — keep spine version, add `!` discrepancy bullet.

9. **Thank-you (one plain line).** "Thanks for a great call today, @Name!" and stop. No joke, no setup sentence (he cut both on 2026-11-19).

10. **Print the chat output in this order:**

    a. **Reminder line** at the very top: "Paste notes: retype `@` in the composer for each mention so Slack resolves the user."
    
    b. **Main recap block** — fenced code block (\`\`\`). The human operator copies the whole fence contents and pastes as a top-level message.
    
    c. **Stage it.** Run `/slacksend` to put the same body in the client channel as a draft (native bullets, a native @mention for the client). Find the channel with `slack_search_channels` and the person's Slack ID from the channel's member list. Report the draft ID and channel link.

11. **Section completeness.** Decisions, Resolutions, `<Client>-to-do`, `<Operator>-to-do`, Next Meeting, Meeting Recording must all exist in the recap. Empty sections render as `• _None captured_`. (His own edits on 2026-11-23 cut a Next Meeting section that held no date, link or decision, so when a section would only say "none", the posted version drops it; list it as a gap in your chat report instead.)

## Optional: MCP draft path (internal channels only)

If the human operator explicitly says to draft in an internal channel (not a client channel), you can use `mcp__claude_ai_Slack__slack_send_message_draft`. In that case:
- Use `<@U0XXXXXXXXX>` syntax for mentions (they resolve via API)
- Extract `channel_id` from an internal reference, not the stakeholders file
- If `mcp_externally_shared_channel_restricted` returns, the channel is Connect after all — fall back to paste and use `@FirstName`
- If `draft_already_exists` returns, tell the human operator to clear or edit the existing draft

This is the exception, not the default.

## Output Format

### Main recap (print inside a code fence)

```
:calendar: **{YYYY-MM-DD} – {MEETING_TITLE}**

{Two-sentence witty thank-you with meeting-contextual humor.}

:brain: **Decisions**
• {Decision 1}
• {Decision 2}

:white_check_mark: **Resolutions**
• {Resolution 1}
• {Resolution 2}

:hammer_and_wrench: **@{ClientFirstName}** (a native mention as the heading, no "-to-do" after it: his edit on 2026-11-19)
• {verb + what} [link label](https://url) if relevant
• {verb + what}

:technologist: **{OperatorFirstName}-to-do**
• {verb + what, one line}
• {verb + what, one line}

:calendar: **Next Meeting**
{What's next}

:camera: **Meeting Recording**
[Recording recap](https://app.fireflies.ai/view/{transcriptId})
```

(The two-sentence witty thank-you in the template is the old shape. Step 9 and the 2026-11-19 ruling replace it with one plain thank-you line.)

### RETIRED 2026-11-19: per-task thread replies (kept for history, do not produce)

Print each task as rendered markdown with clear separators:

---

**Task 1**

**[{Owner Name} -- Bulk re-categorize old jobs](https://app.fireflies.ai/view/{id}?t=1395)**

Re-categorize at the data layer:
• OLD-CODE-A → New Category A
• OLD-CODE-B → New Category B

Started live on the call; finish the rest.

---

**Task 2**

**[{Owner Name} -- Schedule division-split scoping meeting](https://app.fireflies.ai/view/{id}?t=2342)**

Pending the client owner's confirmation on sale timeline. If inside next month, put it on the calendar this week.

---

## Gotchas

- **You will be tempted to reach for `slack_send_message_draft` in client channels.** Don't. Client channels are Slack Connect; the MCP returns `mcp_externally_shared_channel_restricted`. Default to paste; draft mode is only for internal channels and only when the human operator asks for it explicitly.
- **You will be tempted to put `<@U0XXXXXXXXX>` in paste output.** Don't. Paste renders it as literal text with angle brackets. Use `@FirstName` — the human operator retypes the `@` in the composer to get a real ping.
- **You will be tempted to skip the "retype @ in composer" reminder.** Don't. Without it, the human operator will paste, hit send, and the mentions won't ping — they'll have to delete and re-paste. The reminder is a one-liner at the top of the output.
- **You will be tempted to print your own tasks as separate thread-reply blocks.** Don't. Retired 2026-11-19: they go in the recap as the operator's to-do list, and nothing is threaded.
- **You will be tempted to list every sub-question inside one client to-do.** "Send me your plan: which days, what voicemail, what emails" was blocked by the Zero-Lift Gate as more than one question. Name the one thing they send. A "decide if you want us to..." item was blocked the same way: leave it out and tell the operator.
- **You will be tempted to stop when the client has no stakeholders file.** Use whatever profile notes you have for who is who and the channel's member list for Slack IDs (worked on 2026-11-19 for a new client).
- **You will be tempted to skip the stakeholders lookup for known clients.** Don't. The file is the source of truth for who's on your side vs the client's — flipping that wrong puts internal tasks in the client's to-do list.
- **You will be tempted to trust the email when identifying a speaker.** Don't. Match on NAME from the transcript `Speakers:` first. If name and email point to different people in the stakeholders file, name wins and you flag with `!`.
- **You will be tempted to treat personal notes as primary by default.** Don't. They win only when >3 lines of the human operator's own typing. Transcript-only is the common case (sync lag).
- **You will be tempted to re-derive action items from raw transcript.** Don't. `fireflies_get_summary` returns pre-parsed action_items with owner + timestamp — start there, rewrite to the human operator's terse style.
- **You will be tempted to invent Slack IDs or guess names.** Don't. If someone isn't in the stakeholders file, ASK. Wrong @mention pings the wrong person in front of the client.
- **You will be tempted to silently merge conflicting claims.** Don't. Spine wins, add `!` discrepancy bullet.
- **You will be tempted to use today's date in the header.** Don't. Use the meeting's actual date from the transcript metadata.
- **You will be tempted to write mrkdwn (`*bold*`, `<url|label>`) in paste output.** Don't. Paste is standard markdown: `**bold**`, `[label](url)`. Rule was validated 2026-04-20.

## Copy Rules (binding)

Before drafting any copy a human outside the building will read, load the canonical standard: `~/[your-knowledge-base]/standards/copy-rules.md` (5th-grade clarity, the strike list, reader-chair persona, receipts, the tool doctrine). It binds this skill's output.
