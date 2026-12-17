---
title: "slacksend — Slack post or draft under the running user's identity"
type: skill
owner: cody
status: active
last_reviewed: 2026-05-19
audience: [agents, ops, founder]
related:
  - a client-reply drafting skill, if you keep one (this skill is the lower-level "stage or send it" primitive)
  - a ship/release skill, if you keep one (its last step can invoke this skill to land the team narrative)
---

# /slacksend — Slack post or draft under the running user's identity

> **Renamed from `/post` on 2026-09-15 at Cody's direction.** The name says where the message goes, not what the skill is allowed to do. The gate is unchanged: **everything is a draft until Cody says "send it" to the exact final text.** Typing `/slacksend` (or `/post`, or any skill name) is a request to stage, never the send key. Same-day origin: a client reply was posted live off "/post both messages" with no "send it"; the hook text already said skill instructions never count.

Lower-level Slack-staging primitive. When the running user says **"post that to #X"**, **"send this to dev-team as me"**, **"drop it in the client channel"**, **"draft this in my DM with a teammate"**, or **/slacksend** — this skill stages the message under the **running user's** Slack identity.

Operator-relative: the same instruction in Cody's session resolves to Cody's identity, in a teammate's session resolves to the teammate's identity. No accidental cross-identity posting.

**Default and mandatory behavior: DRAFT.** A message may be sent only after the global two-key gate passes in the current conversation: the operator explicitly authorizes the outbound action AND approves the exact final body. Any edit after approval requires new approval. No channel, internal audience, skill, urgency, acknowledgement, or tool path is an exception. Keep this rule as a standalone doc in your own knowledge base (an "outbound messages require explicit permission" standard); the hook in `hooks/slack-send-gate.py` enforces it mechanically.

**Don't stage a nudge to a teammate about work they can already see.** If a client wrote to them, they're on the thread, they asked the question, or it's in a channel they're in, there is no draft at all, not even a "flagging in case it got buried". Cody, 2026-12-03: "We never bother a teammate with work they have visibility to."

## Mode selection — draft vs. direct post

| Target | Mode | Mechanism |
|---|---|---|
| Any channel, including the internal dev channel | **Draft unless the two-key send gate passes** | Draft tool or approved send path |
| Any client channel, Slack Connect channel, external channel | **Draft** | `mcp__claude_ai_Slack__slack_send_message_draft` |
| Any DM (with a human — Cody, a teammate, a client contact, anyone) | **Draft** | `slack_send_message_draft` |
| Threads in any of the above | Same as parent channel's mode | Same |
| Ambiguous / unsure whether internal-only | **Draft** (default) | `slack_send_message_draft` |
| **Draft path when the Slack MCP is down/not connected** | **Draft** | **xoxp `drafts.create` fallback (see Bootstrap section) — route there IMMEDIATELY, in the same turn, without stopping to report the MCP error** |

There is no direct-post exception list. Everything is a draft unless the operator explicitly authorizes sending the exact approved body. If the instruction is ambiguous, draft.

🔴 **The MCP erroring is NOT a stop condition.** `MCP server not connected` / tool-not-available on `slack_send_message_draft` means: fall through to the xoxp `drafts.create` fallback in the same turn (MCP failures are routine, not exceptional). Ending the turn on the MCP error to ask the operator is the failure mode this row exists to prevent (2026-09-01: the operator had to interrupt with "use personal slack token!" — the fallback was already written in this skill, just buried in Bootstrap).

## When to use

- **Direct invocation:** `/slacksend`, "post to #channel", "post this in Slack", "send it to <channel>", "draft this in my DM with <human>"
- **A ship/release step** — Slack narrative for a change; stages a team-channel draft unless the global two-key send gate has already passed
- **A client-reply skill's alternate landing** — when the operator wants a draft staged in a specific Slack location (DM, thread, channel) instead of the standard paste-into-clipboard path

## When NOT to use

- Posting on another human's behalf (banned — an agent posted for a business partner on 2026-04-23 and the rule came out of that)
- Posting as an agent bot — those have their own bot tokens and their own narration patterns. This skill is strictly *running-user identity*
- Direct-posting to any channel before the global two-key send gate passes

## Auth — two surfaces, two paths

**Draft path (`slack_send_message_draft`):** uses the operator's Claude.ai Slack MCP integration, which the operator authorized during Claude.ai onboarding. No file-based credential needed for this path.

**Direct-post path (`chat.postMessage`):** uses the operator's personal xoxp at `~/.config/me/slack-token.env`. Required only for direct-post mode.

**⚠️ Cody's Mac Studio (verified 2026-10-05): `~/.config/me/slack-token.env` does not exist.** His xoxp lives in a read-token file at `~/.config/agents/slack-read.env`. **Drafts work with no token handling at all (fixed 2026-10-05):** `create-rich-draft.py` finds that file and its `SLACK_READ_TOKEN` key itself, so run the helper with NO `--token-file`, no token env var, and no `test -f` on a token path in the same command. The gate (`hooks/slack-send-gate.py`) is a regex over the Bash command text: it denies anything containing `slack-token.env`, `SLACK_USER_TOKEN`, or `chat.*`, and a bare helper call contains none of them. If a draft command gets denied, the cause is a token string you typed, never the draft path: drop the string and re-run in the same turn. Do not hand the operator a script or paste-it-yourself text for a draft. A PreToolUse hook blocks any Bash call that touches the personal token, reads included, unless the one-shot send marker is present; never use the send marker to unlock a read. For a READ (e.g. a DM the bots can't see, which all return `channel_not_found`), write a tiny script to a SHORT path (`/tmp/x.sh`, since long `!` commands get wrapped and broken by the terminal) and have the operator run `! bash /tmp/x.sh`; delete it after.

**⚠️ A teammate's Mac (verified 2026-10-05): no draft path at all.** `~/.config/me/slack-token.env` does not exist and the claude.ai Slack connector was unauthorized, so neither `drafts.create` nor `slack_send_message_draft` could stage under his identity. Check with `test -f ... && echo present || echo missing` (a bare `&& echo` prints nothing on a miss, which reads like success in a combined command). When both paths are down, put the final text in chat for him to paste, and only use a Slack bot-post tool after the two-key send gate passes. **A bot-post tool posts as the app, not as the person (verified 2026-10-07).** The message shows under his name with an app tag, so tell him before sending anything where that matters. It uses `chat.postMessage` mrkdwn, so convert `**bold**` to `*bold*`, and a bare `#123456` renders as a color swatch. Fix: seed his xoxp at the canonical path (Bootstrap section).

```env
SLACK_USER_TOKEN=xoxp-...
```

- File is `chmod 600`, owned by the running user
- Path is identical on every operator's machine — `~/.config/me/` resolves to the home directory of whoever is running Claude Code
- Each operator's file contains **their own** xoxp token
- File is **local-only**: never synced to the shared knowledge base, never committed, never propagated across machines

**Why this works architecturally:** the skill (shared knowledge) references a path; the path resolves per-machine; the contents are operator-private. A teammate who pulls this skill via the synced repo and runs `/slacksend` will use *their* token at the same path, not the original author's.

If the xoxp file is missing AND the request requires direct post: halt with the bootstrap block (below). Never fall back to another identity.

## Steps

1. **Resolve channel.**
   - If the user named a channel ID (matches `^C[A-Z0-9]+$` or `^D[A-Z0-9]+$` for DMs), use it directly.
   - If they named `#channel-name`, resolve via `slack_search_channels` or a hardcoded map (see "Known channels" below).
   - If they named a person (e.g., "DM with a teammate"), resolve via `slack_search_users` → use returned user_id as channel_id (DM channels accept user IDs on the MCP path only; see the gotcha on `--channel` below).
   - If they pasted a Slack permalink, parse `channel` (and `thread_ts` if `?thread_ts=...` is present) from the URL.
   - If ambiguous, ask one tight question — don't guess.

2. **Select mode.**
   - Missing explicit send/post/reply/schedule/publish authorization → draft.
   - Missing word-for-word approval of the exact final body → draft.
   - Both keys present → use the authorized send path without changing the body.
   - When in doubt: draft.

3. **Resolve thread (optional).** If the message is a reply, capture `thread_ts` from the parent message permalink or operator instruction. Threads inherit the parent channel's mode.

   **3a. ALWAYS read the entire thread before drafting a reply.** If `thread_ts` is set (or implied by "reply to that thread"), call `slack_read_thread` and read every message — parent + every reply — before composing. The draft must be an *organic* response to what's already been said and done in the thread, not a context-free dump that ignores prior turns. Reference what people already did (deletes, asks, confirmations); don't re-state things the thread already covered; pick up the thread's voice/cadence. Mechanical version: read parent → read all replies → THEN draft. Validated 2026-05-19 (a client thread where a teammate had already replied "Deleted the duplicate job" — the initial draft attempt ignored that reply and would have read as tone-deaf and uncoordinated if posted).

4. **Compose the message body.** Follow the formatting conventions in the "Format" section below. *Critical:* never use `>` for blockquotes when staging via the MCP draft path — they ship escaped as `&#62;`.

   **4a. Voice gate (LOAD-BEARING for any body the agent drafts or edits).** Everything staged by this skill ships under the running user's identity, so before composing anything beyond a verbatim paste, load the right voice spec **by register** and run the provenance gate. Verbatim operator-supplied text skips this gate (it's already their voice — don't sterilize it).

   **Read his own edits first (learning loop, 2026-11-13).** Before composing, read `references/voice-lessons.md` in full (what Cody changed in past Slack drafts before posting) and the `## Rules` section of `../email/references/voice-lessons.md` (moves that hold across channels). Rules there win over the generic spec. Name in the report which lessons shaped the draft.

   **Register routing (Cody sessions):**
   - **Slack message, DM, or client-channel prose — the common /slacksend case** → `~/[your-knowledge-base]/standards/voice-conversational-spec.md`. This is the spec induced from Cody's real texts + spoken meetings + ~230 authentic client-channel messages. Its "Professional Dial" + "client-channel voice" section IS the register /slacksend ships in ("Hey [name]", "just" softener, "no worries", direct-but-warm, humor recedes under focus). This is PRIMARY for /slacksend.
   - **Formal client letter / brief-style prose** → `~/[your-knowledge-base]/standards/voice-spec.md` (written/client register). Use when the body is a long polished letter, not a Slack-native message.
   - Both share the AI-tell strike list and the em-dash ban. When unsure which register, default to the conversational spec — /slacksend is a Slack tool.

   **Provenance gate (§0 of the conversational spec — RUN before staging any non-verbatim body):** never ship a distinctive phrase, opener, closer, or label-construction Cody has never actually said, even an in-character one. Before staging, grep each candidate signature phrase against his corpus (synced to every machine):
   ```bash
   grep -ci "candidate phrase" \
     ~/[your-knowledge-base]/voice-corpus/my-work-chat.txt \
     ~/[your-knowledge-base]/voice-corpus/my-texts.txt
   ```
   Zero hits on a *distinctive construction* (openers/closers/labels/signature turns — where AI-isms hide; ordinary words like "and"/"tested" are not policed) → rewrite it from something attested. A richer local-only superset may exist at `~/.cody-voice/corpus.txt` — add it to the grep if present. Origin: 2026-07-23, Cody's directive — "you're not allowed to invent phrases that I have never once said" (the "One heads up:" fabrication). The provenance gate is what killed it.

   **4a-bis. Human authorship — NO agent names in the body (BINDING, Cody 2026-07-24).** Every message this skill stages ships from the person behind the keys, written as that person. Agent names never appear in the body — not as cc's, not as addressees, not as narrative credits ("the research agent found…"). That pattern leaks from AGENT templates (an agent's own story template that ends with agent cc's) — when a human posts via /slacksend, strip it: the work is simply "we/I". An agent's posting template applies to that agent's own bot posts only, never to /slacksend. If an upstream draft (a change note, a support-skill output) contains agent references, remove them at compose time.

   **4b. Zero-lift tripwire (client-visible surfaces only).** If the body asks the recipient to perform work — especially list-homework language ("work through", "at your pace", "go through the list", "review these", or a request to test/verify something we changed) — STOP and run a Zero-Lift check (a rule from a client-reply skill, not in this repo): enumerate every client action, keep only physical-access items and at most one specific preference question; ambiguous calls are OURS, announced with reasoning + invited pushback, convert the rest to our work (do reversible things outright; irreversible things move on a default-forward veto window, never a blocking ask). Never ask a client to verify a fix we already verified. Origin: 2026-07-03, a client message that handed the client a cleanup list.

   **4c. Commitment Gate (BINDING — run on every body before staging, mechanical like 4b).** A `/slacksend` message may only make a forward-looking commitment the operator EXPLICITLY authorized *for this post*. Zero-lift asks "what work does this put on the reader?"; the Commitment Gate asks the mirror question: **"what work does this put on US, and did the operator agree to it?"** Both must pass.

   Mechanical steps (you cannot skip what you must enumerate):
   1. **Enumerate every commitment in the draft.** A commitment = any statement that promises a future action, deliverable, deadline, or capability from your company. Tells: future tense aimed outward ("I'll", "we'll", "I'm building/making/setting up/putting together", "you'll get", "by [day/date]", "before I hand it over", "next step is", "I'll get you on X"). Write the list out.
   2. **Trace each to the operator's instruction for THIS post.** Keep a commitment ONLY if the operator named it (verbatim or unmistakably implied) in the ask that triggered this `/slacksend`. Prior analysis you did, a recommendation from a support or verification run, or "it would be good to offer" are NOT authorization — those are yours to *propose to the operator*, never to *promise to the client*.
   3. **Anything unauthorized: STRIP it, then surface it back to the operator as a proposal** ("I can also offer them the labeled revenue view — want that in?"). One tight question, before or after staging; never bake it into the client's copy first and mention it later.

   The line that survives is descriptive, not promissory: explaining what already happened or what is true now (the diagnosis, the reconciled numbers, "nothing's broken") always passes; committing your company to future work does not, unless step 2 clears it. When in doubt, describe and offer — don't promise. Origin: 2026-07-07 — a `/slacksend` draft baked in "I'm building you one clean view... I'll square it against your live QuickBooks before I hand it over"; the operator authorized only the gap explanation, a Google-Reviews-by-Friday line, and the Thursday note. The view + QuickBooks-reconciliation deliverable was invented by the agent and never agreed to.

   **4d. Readback Gate (BINDING — client-visible surfaces, mechanical like 4b/4c).** 4c polices promises; 4d polices claims that something is already done. Enumerate every done-claim in the body ("it's in QuickBooks as INV-8", "pushed it through", "fixed", "the CRM now shows") and every ID/amount/status attached. Each needs a receipt in the session output: `system · object ID · field = value · read at <UTC>`, read by ID from the system the claim names, after the action. An automation platform's "success", a webhook reply, an automation status, or our own spreadsheet mirror of another system does not count. Copy amounts from the readback, not our math. No receipt → read back first, or rewrite as in-progress. Keep this as a standalone rule in your own knowledge base ("done claims need system readback"). Origin 2026-10-05: an invoice was reported done in a client message without being read back.

5. **Preview in chat.** Before staging, show the message body to the operator as a code-block preview so they can edit before commit. For one-liner ack messages this can be skipped; for anything multi-paragraph or going to a client-visible surface, the preview is non-negotiable.

   **5a. Self-reference scan (mechanical, run every time before staging).** The message ships under the running user's identity, so the running user is "I/me/my" everywhere — never their own name in third person. Scan the body for the running user's first name and any third-person self-reference ("Cody's channel," "Cody is planning to," "have Cody…," "the operator will…"). Each one is a bug — rewrite to first person ("my channel," "I'm planning to"). This catches the subtle case the abstract "you're the conduit" gotcha misses: a message that's 90% first person with two leaked third-person self-references still reads as the agent narrating on the sender's behalf. Validated live 2026-06-09 (a handoff DM said "Cody's channel" / "Cody's planning to send a hold" inside a DM Cody himself was sending).

6. **Stage the message.**

   **6a. Direct post path** (only after the global two-key send gate passes):
   - Load token from `~/.config/me/slack-token.env`. Halt with bootstrap block if missing.
   - POST via `chat.postMessage`:
     ```bash
     curl -s -X POST "https://slack.com/api/chat.postMessage" \
       -H "Authorization: Bearer $SLACK_USER_TOKEN" \
       -H "Content-Type: application/json; charset=utf-8" \
       --data @payload.json
     ```
   - Payload:
     ```json
     {
       "channel": "<channel_id>",
       "text": "<message in Slack mrkdwn>",
       "mrkdwn": true,
       "unfurl_links": false,
       "unfurl_media": false,
       "thread_ts": "<optional>",
       "as_user": true
     }
     ```
   - Capture `ts`, fetch permalink via `chat.getPermalink`.

   **6b. Draft path** (everything else):
   - Call `mcp__claude_ai_Slack__slack_send_message_draft` with the resolved `channel_id` (channel ID for channels, user ID for DMs) and `message` body.
   - The draft lands in the operator's "Drafts & Sent" area, attached to the target channel/DM.
   - Only ONE attached draft per channel — if a draft already exists, the tool errors with `draft_already_exists`. Tell the operator to delete the existing draft in Slack UI before retrying. There is NO `slack_delete_draft` MCP tool.

7. **Handle errors.**
   - Direct post: `ok: false, error: not_in_channel` → tell the operator to join via Slack UI; do NOT auto-join with bot scopes. `token_revoked` / `invalid_auth` → halt with re-seed instructions.
   - Draft: `draft_already_exists` → ask operator to clear the existing draft, retry. `channel_not_found` → operator may lack access; recheck channel resolution.
   - **Draft silent-failure detection (validated 2026-05-19):** the MCP sometimes returns `result: "Draft message is created..."` AND a `channel_link` AND `widget_id` BUT NO `draft_id` field — that's the silent-failure shape. It means an existing draft blocked the replacement and the MCP didn't error explicitly. **Treat presence of `draft_id` as the only valid success signal.** If `draft_id` is absent, tell the operator the previous draft is still in the channel and they need to discard it before the new content lands. Do not pretend the stage succeeded based on `result` text alone.
   - Any other error → surface verbatim.

8. **Report.** See "Output Format" below.

9. **Backfill (if the message came from a ship/release step).** Update the Slack post URL on whatever deploy log row you keep, in the same turn.

10. **Learn from what was actually posted (the loop).** Every staged draft is recorded: `scripts/create-rich-draft.py` does it on its own (it prints `"recorded": ...`). Any other path (the MCP draft tool, a body handed to Cody to paste, a support-skill draft a teammate will post) records right after staging: `python3 scripts/slack-learn.py record --channel <id> [--thread <ts>] --body-file <body.txt> --source slacksend|se|respond|agent`.
    When Cody says "posted", "sent" or "sent my version", or at the start of the next `/slacksend` run, run `python3 scripts/slack-learn.py`. It finds the human post in that channel or thread, cuts nothing (Slack has no signature), and prints CHANGED / CUT / ADDED with a kept %. The pair is saved privately under `~/[your-private-notes]/voice/slack/pairs/`. Then sort the changes exactly as `/email` Step 10 does: **content** (facts from outside the draft) is logged only, **moves** (how he said it) go into `references/voice-lessons.md` (Watching, promoted to Rules at two sightings), and a gate he broke goes under Gate conflicts. No edits is a result too: log "posted as staged". Report in three lines: what changed, lessons added or promoted, gate conflicts.

## Format — what message bodies look like

The MCP text path, native rich-draft API path, and direct-send path use different
formats. Use native rich-draft blocks for any draft that needs a semantic list.

### Draft path (`slack_send_message_draft` MCP) — STANDARD markdown

The MCP tool description says it explicitly: "standard markdown. Supports **bold**, _italic_, `code`, ~strikethrough~, >blockquotes, lists, links, and code blocks." The MCP converts to Block Kit rich_text at send time.

- **Bold:** `**double asterisks**` (NOT `*single*` — single asterisks ship as literal `*text*` in the saved draft)
- **Italic:** `_underscore_` or `*single asterisk*` (the MCP treats single asterisk as italic in standard markdown)
- **Inline code:** `` `backtick` ``
- **Fenced code:** triple backticks
- **Semantic lists:** do not rely on this path. `•`, `-`, and `*` can save as literal text instead of Slack list nodes. Use the xoxp native rich-draft path with `rich_text_list`.
- **Numbered lists:** do not rely on this path. Use `rich_text_list` with `style: "ordered"` through the native rich-draft helper.
- **User mentions / @-tags:** `<@USER_ID>` — angle brackets, `@`, then the Slack user ID. Plain text names (e.g. "Jamie") do NOT auto-link, even if that person is in the channel. Slack renders `<@U0XXXXXXXXX>` as `@Name`. Look up user IDs via `slack_search_users` or capture from a thread you've already read. Validated 2026-05-19 (Cody discarded a draft because a teammate wasn't actually tagged).
- **Channel mentions:** `<#CHANNEL_ID|channel-name>` for inline channel link, OR `<#CHANNEL_ID>` for bare link.
- **Links:** standard markdown `[label](https://url)` works on this path.
- **NESTED CONTENT (drafts inside drafts, quoted text inside a message):** `**bold labels**` plus em-dash horizontal rules. **NEVER use `>` blockquotes via the MCP draft path** — they HTML-escape to literal `&#62;` text in the saved draft. Validated 2026-05-19.
- **No em-dashes inline as sentence breaks** when staging under Cody's identity to client-visible surfaces — Cody-voice register avoids them. Em-dashes used as a visual horizontal-rule separator (`——————`) are a pragmatic exception.

### Direct post path (`chat.postMessage` via xoxp curl with `mrkdwn: true`) — Slack mrkdwn

Slack's native mrkdwn dialect, parsed server-side at message time:

- **Bold:** `*single asterisk*` (NOT `**double**` — that ships as literal asterisks)
- **Italic:** `_underscore_`
- **Inline code:** `` `backtick` ``
- **Fenced code:** triple backticks
- **Bullets:** `•` (Unicode bullet, U+2022). Slack mrkdwn does NOT parse `-` as list syntax in the legacy parser.
- **Numbered lists:** `1.`, `2.`, etc. **Will likely render as plain digits** with this dialect too unless you opt into Block Kit rich_text blocks. Default: use bullets. Test before relying.
- **User mentions / @-tags:** `<@USER_ID>` — same syntax as draft path.
- **Channel mentions:** `<#CHANNEL_ID|name>` — same.
- **Links:** Slack-style `<https://url|label>` (angle brackets, pipe-separator). Standard `[label](url)` may not render correctly via this path.
- **Section headers:** `*Bold label*` as the line; no `#` heading syntax.

### Quick reference

| Element | Draft (MCP text) | Draft (xoxp rich blocks) | Direct post (xoxp) |
|---|---|---|---|
| Bold | `**double**` | text element style | `*single*` |
| Italic | `_under_` or `*single*` | text element style | `_under_` |
| Real list | unreliable | `rich_text_list` | use Block Kit or accept text bullets |
| @-mention | `<@U_ID>` | `user` element | `<@U_ID>` |
| Link | `[label](url)` | `link` element | `<url|label>` |
| Code | `` `back` `` | text element style | `` `back` `` |
| Blockquote | NEVER (escapes to `&#62;`) | `rich_text_quote` | unverified, avoid |

**If a draft needs real list formatting, use the xoxp rich-draft helper.** Browser composer controls are a fallback, not the canonical path. Formatting limitations never authorize a direct post.

### Example — properly formatted draft body (MCP draft path)

```
<@U0XXXXXXXXX>, quick handoff for the 2pm.

**Artifacts** (in `~/[your-knowledge-base]/clients/foo/sales/`):
• `proposal.html` — leave-behind
• `pitch.html` — 15-slide walkthrough

**Context**: brief situation summary in 1-2 sentences.

**Draft message for the client below, send / edit / skip:**

——————

Hey [client], here's the thing in their voice.

Three points:
• First point.
• Second point.
• Third point.

[sender name]

——————

I'm in the room or out, your call.
```

Note: this MCP example uses visual bullet characters, not semantic Slack list nodes. Use the native rich-draft helper when real lists matter.

## Bootstrap on a new machine

If `~/.config/me/slack-token.env` doesn't exist and the request is a direct post:

```bash
mkdir -p ~/.config/me && umask 077
echo 'SLACK_USER_TOKEN=xoxp-<their-token-here>' > ~/.config/me/slack-token.env
chmod 600 ~/.config/me/slack-token.env
```

Token source: each operator generates their own xoxp- OAuth token from a Slack app they install in the workspace, scoped to `chat:write`, `chat:write:user`, `channels:read`, `groups:read` at minimum. A workspace admin can guide them through the Slack app-creation flow.

If the request is a draft and the Claude.ai Slack MCP isn't connected: use the **xoxp drafts fallback** below before telling the operator to connect anything.

### Canonical draft path via xoxp — `drafts.create`

Use this path by default. It does not depend on whichever Claude/Codex account or MCP connection is active. Slack's undocumented `drafts.create` endpoint works with the operator's personal xoxp token and stages a real draft, attached to a channel or thread, without sending anything.

**Token type is not interchangeable:** use `xoxp`, never `xoxb`. A draft belongs to a human user's **Drafts & sent** area. A bot token cannot own that draft and is rejected for this endpoint. Operators who move between machines or AI accounts still use their own machine-local xoxp token at `~/.config/me/slack-token.env`; pass `--token-file` when a machine has multiple Slack-user identities.

Use the canonical helper, which accepts native Block Kit `rich_text` blocks and prints only `ok`, `draft_id`, and `error`:

```bash
python3 ~/[your-knowledge-base]/skills/slacksend/scripts/create-rich-draft.py \
  --channel C0XXXXXXXXX \
  --thread 1234567890.123456 \
  --expect-list-items 2 \
  --expect-user U0XXXXXXXXX \
  --blocks-json "$BLOCKS_JSON"
```

For real bullets, use `rich_text_list`; for a real @mention, use a `user` element. Do not simulate bullets with `•`, `-`, or `*` text:

```json
[
  {
    "type": "rich_text",
    "elements": [
      {
        "type": "rich_text_section",
        "elements": [
          {"type": "user", "user_id": "U0XXXXXXXXX"},
          {"type": "text", "text": " Here is the update:\n"}
        ]
      },
      {
        "type": "rich_text_list",
        "style": "bullet",
        "indent": 0,
        "elements": [
          {
            "type": "rich_text_section",
            "elements": [{"type": "text", "text": "First item"}]
          },
          {
            "type": "rich_text_section",
            "elements": [{"type": "text", "text": "Second item"}]
          }
        ]
      }
    ]
  }
]
```

The expectation flags are the formatting gate. Set `--expect-list-items` to the
number of bullets or numbered items in the approved copy. Add one `--expect-user`
for every person who must be tagged. The helper fails before the API call when:

- bullet characters, hyphens, asterisks, or typed numbers imitate a list inside
  a text element;
- raw `<@USER_ID>` markup appears instead of a native `user` element;
- the native list-item count differs from the expected count;
- a required user mention is missing;
- the opener repeats one of your own messages, or another staged draft, in the same conversation within 36 hours (voice-lessons Rule 11; `--allow-repeat-opener` for a deliberate repeat);
- Slack returns success without a real `draft_id`.

Do not bypass the helper with an ad-hoc curl or old inline Python snippet. Run
`--validate-only` when testing a payload without creating a draft.

Validated 2026-07-26 for basic rich-text drafts and 2026-09-10 for native
`rich_text_list`, `user` mentions, and preflight rejection of faux formatting.
Body is Block Kit rich text, not mrkdwn. The endpoint is undocumented; if Slack
removes it, stop and report the loss of the draft path. Do not fall through to a
send action.

**Hard limits (validated 2026-07-26):** `drafts.update` and `drafts.delete` return `not_allowed_token_type` on xoxp (they want a browser session token), and a destination holds at most ONE attached draft (`attached_draft_exists` on re-create). So xoxp drafts are **write-once**: get the text and native block structure right BEFORE staging. Iterating requires discarding the existing draft in Slack first. Never press Return while automating Slack's composer; Slack may treat it as Send. Run every provenance/banned-word check against the FULL strike list in `voice-spec.md` (~line 57), not the summary line in the conversational spec.

**Folders.** The helper and `slack-learn.py` read two optional environment variables so you can point them at your own folders: `KNOWLEDGE_BASE` (default `~/knowledge-base`) and `PRIVATE_NOTES` (default `~/private-notes`); `SLACK_VOICE_DIR` still overrides the pairs folder directly.

## Known channels

Keep your own short table here: channel name, channel ID, mode, notes. Shape:

| Channel | ID | Mode | Notes |
|---|---|---|---|
| `#development-team` | `C0XXXXXXXXX` | **Draft unless two-key gate passes** | Internal audience does not bypass the global outbound-message gate. |
| An agent's home channel | `C0XXXXXXXXX` | (N/A — agent's home) | That agent posts under its own bot token; don't use this skill |
| A client's shared channel | `C0XXXXXXXXX` | Draft | Slack Connect with the client team |
| Any other client channel | varies | Draft | Slack Connect or client-visible; draft is canonical |
| Your DMs with humans (teammates, clients) | varies | Draft | Human-readable recipient → always draft |

## Gotchas

- **You will be tempted to open a section with a label: `*Dates that matter:*`, "One more:", "Next steps:", "Quick update:".** Don't. That's an announcer label: a few words and a colon that name what's coming instead of saying it, which turns a message to a person into a form. Cody, 2026-12-15, on an email to a client's owner about changing how his reps are paid: "Dates that matter" was "AI sloppy", and he rewrote "One more: what's the buy-in like from your reps?" as "Out of curiosity... what's the buy-in like from your reps?" His lead-in says why he's asking and how to take it. The label made it item five on a checklist. Say facts and dates as sentences. Give a list a lead-in sentence said to a person ("Two things I need from you by Friday:"). Labels inside list items stay. The `*Bold label*` header in Format is for a recap or announcement that truly has sections, not a message to one person. Check the body text with `python3 skills/email/scripts/label-check.py <file>`. Full rule: `/cody` Gotchas.
- **You will be tempted to stage a new top-level post to people who already have a live thread with the operator that day.** Read the day's channel history first and stage in that thread. And when he says "sent" but posted it in a thread, `slack-learn.py` prints `PENDING ... not posted yet`, because the pending record has `"thread": null`. Find the thread with `conversations.history` + `conversations.replies` (read token), set `thread` to the parent `ts` in the pending JSON under `~/[your-private-notes]/voice/slack/pending/`, and run the script again. (2026-11-20: staged top-level in a client channel, posted as a reply in a same-day thread; voice lessons Watching 18.)
- **You will be tempted to read `"ok": true` from `create-rich-draft.py` as "the wording gate passed".** When the helper's judge call runs long it prints `timed out after 25 seconds); regex tier only` and still stages. Only the pattern check ran. Say so in the report and read the body against Zero-Lift yourself before staging, because the draft is write-once. Seen 2026-11-17 on a ~1,700-character client post with two lists (validate-only and the real call both timed out). **Repeated 2026-11-18 (both runs timed out) on a slower second machine, where even a one-line `claude -p --model haiku` takes ~15 s cold.** What worked: rebuild the same judge prompt with the message text and run it by hand with no timeout, `claude -p --model haiku "$(cat judge-prompt.txt)"`; it answered `ALLOW: Announcement only…` in under two minutes. Put that verdict in the report. The 25 s limit lives in the optional `zero-lift-gate.py` hook (see the Zero-Lift note above; not in this repo), which is a gate: name it to Cody, don't raise it yourself.
- **You will be tempted to leave people untagged because their Slack id isn't in the client's stakeholders file.** Look it up before staging (`users.lookupByEmail` or the channel's member list with the read token) and write it into the stakeholders file. On 2026-11-17 a client post was staged with a typed name, and Cody added the @mention by hand before sending (voice lessons, Watching 9).

- **You will be tempted to treat the internal dev channel as a direct-post exception.** Don't. There are no channel exceptions. Draft unless the operator explicitly authorizes the outbound action and approves the exact final body.

- **You will be tempted to use `>` for blockquotes when staging a draft.** Don't. `slack_send_message_draft` HTML-escapes leading `>` to literal `&#62;` characters in the saved draft, even though the tool docs claim blockquotes work. Use `*bold labels*` + em-dash horizontal rules (`——————`) to delimit nested content instead. Validated 2026-05-19.

- **You will be tempted to retry a draft when `draft_already_exists` fires.** Tell the operator to delete the existing draft manually first. There is NO `slack_delete_draft` MCP tool — failed iterations stack up in the operator's drafts list and require manual cleanup in Slack UI. Plan for this when iterating: get the format right BEFORE staging.

- **You will be tempted to post as an agent bot when the MCP fails on a Slack Connect channel.** Don't. The rule against an agent bot posting on a human's behalf is binding. If the running user wants the staging under their identity, this skill is the path — and that path is DRAFT for client-visible channels.

- **You will be tempted to "fall through" to a hardcoded fallback token when the operator's xoxp- isn't seeded and direct-post is required.** Don't. Halt and instruct setup. The whole point of operator-relative is that the absence of the operator's own token means *that operator should not be posting* — full stop.

- **You will be tempted to leak the token value into shared knowledge.** Don't. Reference the *path* (`~/.config/me/slack-token.env`), never the contents. The path is shared knowledge; the contents are operator-private.

- **You will be tempted to update the canonical path to include the operator's name (e.g., `~/.config/cody/slack-token.env`).** Don't. The `me` segment is the architectural guardrail — same path for every operator, different contents per machine. Personalizing the path defeats the design.

- **You will be tempted to use `as_user: true` without checking your token type.** Only xoxp- (user) tokens honor `as_user`; xoxb- (bot) tokens always post as the bot. This skill only accepts xoxp- for the direct-post path — enforce that at load time by checking the token prefix.

- **You will be tempted to format the staging as if you (the agent) are the author.** Don't — you're the conduit, not the author. The text is what the operator wrote, or what you drafted *for review and they approved*. The Slack staging reads as the operator's voice, not the agent's narration of the operator's voice. **The subtle tripwire: a mostly-first-person message with one or two third-person self-references to the running user** ("Cody's channel," "Cody's planning to send a hold") — it doesn't *feel* like agent narration, so it slides past this rule. Run the Step 5a self-reference scan to catch it; the running user's own name should never appear in third person in a message they're sending. Caught live 2026-06-09 (a handoff DM).

- **You will be tempted to treat a vague request as send permission.** Draft. Sending requires an explicit outbound verb and word-for-word approval of the exact final body in the current conversation.

- **You will be tempted to skip the preview-in-chat step on a multi-paragraph message.** Don't. The operator reviews the body in chat before staging. For a one-line `:thumbsup:` ack on an internal channel, fine. For anything they'll see in a Slack drafts list with N other things competing for attention, preview first.

- **You will be tempted to promise the client a next step your own analysis surfaced, because it's genuinely a good idea.** Don't — that's the exact 4c Commitment Gate failure. A support-run or verification recommendation ("build a labeled revenue view," "I'll reconcile against live QuickBooks") is yours to *propose to the operator*, never to *bake into the client's copy as your company's promise*. Good idea ≠ authorized commitment. Enumerate every future-tense "I'll/we'll/I'm building/by-[date]" line, and if the operator didn't name it in THIS post's ask, strip it and offer it back. Origin: 2026-07-07 — the agent promised a client "one clean view... I'll square it against your live QuickBooks" off its own findings; the operator authorized only the gap explanation, Google-Reviews-by-Friday, and the Thursday note.

- **You will be tempted to follow the Mode table and stage drafts through the Slack MCP.** On 2026-11-13 Cody ruled "use slack token not mcp ever". Stage through the xoxp `drafts.create` helper (`scripts/create-rich-draft.py`), not `mcp__claude_ai_Slack__*`, and treat the table rows that name the MCP as stale.

- **You will be tempted to pass a user ID as `--channel` to `create-rich-draft.py` for a DM.** `--validate-only` passes, then the real call fails `invalid_channel`, because the helper sends `--channel` straight through as the destination. The "DM channels accept user IDs" rule holds only for the MCP path. Give the helper the DM's `D...` conversation id. (2026-10-28)

- **You will be tempted to think `--validate-only` skips the Zero-Lift Gate.** When the optional gate script is present, the helper runs it (an LLM judge plus a regex) on every client-channel draft, validate-only included, and skips that check with a note if no gate script is installed (set `ZERO_LIFT_GATE_REQUIRED=1` to fail closed instead). It blocks "let me know which" and "they stay unless you say otherwise" over a list of calls, and anything that asks the client more than physical-access items plus one preference question. Since 2026-11-19 it allows any number of client-only actions, each needing something only the client has (their files or office server, their passwords into our vault, granting us access, their phone, money, signature or presence), e.g. a kickoff to-do list of access items. It still blocks any item we could do with access we already have, approving or confirming records before we act, and more than one question. `ZERO_LIFT_GATE=off` is Cody's alone (he runs it with `!`); the send-gate hook denies an agent that sets it. A passing shape: introduce the list as a past-tense report ("Everything you wrote is in. Where the wording changed, here's why:") and keep one separate question. Drafts are write-once, so get the wording right before staging. (2026-11-08, 2026-11-10)

- **You will be tempted to stage a draft in a client's own Slack workspace.** The helper drafts only with the operator's xoxp token, which belongs to the operator's own workspace. A channel in a client's workspace (a different `T...` team id) returns `invalid_channel` even though validate-only passed. Don't retry. Hand the operator paste-ready text. (2026-11-10)

- **You will be tempted to copy the Slack user token onto a machine that lacks it.** A laptop without `~/.config/agents/slack-read.env` and `~/.config/me/` fails with `not_authed`. Run the helper on a second machine that has the token, over ssh instead: copy the blocks JSON over, run `create-rich-draft.py` there, delete the temp file. That staged a real draft in a project channel on 2026-11-13. The Step 10 loop lives there too: the helper records the pending draft under that machine's `~/[your-private-notes]/voice/slack/pending/`, so when Cody says "sent" run `ssh <that-machine> 'cd ~/[your-knowledge-base] && python3 skills/slacksend/scripts/slack-learn.py'`, not the local script. A DM thread draft works the same way with the DM's `D...` id plus `--thread`. (2026-11-20: three drafts staged and diffed this way.)

## Output Format

After staging, print:

```
Mode: <direct post | draft>
Target: <channel_name_or_id>
[Permalink: <url>]              ← direct post only
[Channel link: <url>]           ← draft only (link to the channel where draft lives)
Author: <running user's name and Slack ID, e.g., "Cody (U0XXXXXXXXX)">
Length: <char count of text>
```

Then any backfill confirmations (deploy log row, ticket, etc.) on subsequent lines.

## Architectural rationale

Slack Connect channels block some MCP-driven direct posts (`mcp_externally_shared_channel_restricted`). That platform limit does not relax the outbound-message gate. Use the draft path by default; use an approved send path only after both keys pass.

The operator-relative credential path solves cross-identity: the same skill works for every operator without leaking anyone's identity. The shared knowledge repo can reference `/slacksend` confidently — when a teammate reads "use /slacksend to send to the dev channel," it resolves to *their* token, not Cody's.

The default-to-draft routing is the institutional response to repeated accidental sends. Cody restated the rule globally on 2026-09-10 after a Slack composer treated Return as Send during a formatting attempt: drafts only unless both keys pass. There are no channel exceptions.
