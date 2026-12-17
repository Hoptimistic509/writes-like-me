# mail: an email lane for agents (Gmail API, credentials from a secrets manager)

`mail.py` drafts, sends, **searches and reads** Gmail for a Workspace or personal mailbox with zero
browser, zero MCP and zero session state. It exists because browser and connector fallbacks for email
are fragile: a connector expires mid-task, a browser profile collides with another session. Reading
mail is a CLI call, and writing mail is a CLI call that lands in Drafts.

It needs python3, a Google OAuth client you own, and either the 1Password CLI (`op`) or a local token
file. No third-party Python packages.

## Use

```bash
python3 tools/mail/mail.py check                         # prove the compose lane
python3 tools/mail/mail.py check --scope read            # prove the read lane
python3 tools/mail/mail.py draft \
  --to you@example.com --subject "..." --body-file msg.txt   # lands in Drafts
python3 tools/mail/mail.py send \
  --to you@example.com --subject "..." --body "one line"     # sends
python3 tools/mail/mail.py search \
  --query "from:client@example.com newer_than:14d" --max 50 [--json]   # Gmail search syntax
python3 tools/mail/mail.py read --id <message id> [--thread] [--json]
```

Options: `--to` and `--cc` are repeatable; `--body`, `--body-file` or `--html-file` (sent as
multipart/alternative with a plain-text fallback); `--attach <path>` is repeatable and the content type
comes from the extension. Over 20 MB raw refuses before the API call.

Things worth knowing:

- **`search` returns at most `--max` messages (default 25), and its "N message(s)" line counts only
  those.** "25 message(s)" can mean 49. Pass `--max 100` before treating the count as a total.
- **Gmail's `subject:"..."` search is word-based, not exact.** To check which version of a draft you have,
  search a phrase only the new body contains.
- **`read` prints the text body only and does not list attachments.** A reply that says "have a look" with
  a .docx attached reads as if nothing came with it. Fetch `messages/<id>?format=full` and walk
  `payload.parts` for a `filename`, then `GET messages/<id>/attachments/<attachmentId>` (base64url `data`).
  The path is relative (`messages/...`, no leading slash), because `gmail()` already prefixes `users/me/`.
- **The text body also drops formatting that carries the answer.** Someone who answers a multiple-choice
  email by highlighting an option or typing in red looks, in `read`, like they skipped the question. Read
  the HTML part and look for `background-color` and `color:` spans before reporting it unanswered.
- **Some notification emails read as nearly empty** (a text-message forward that prints only a number, a
  calendar "propose new time" reply with a blank body). The content lives in the HTML part or an attached
  `.ics`. Run `read --json` and strip the tags.
- **Drafts made through the API carry no Gmail signature.** Gmail inserts it only in the web composer. Fetch
  the real one with the read token (`GET settings/sendAs`, the default entry's `signature`) and append it to
  the HTML body, with a text version in the fallback. The same is true of API sends.
- **Deleting a draft raises after it works.** Gmail answers a draft delete with an empty 204 body; the
  current `gmail()` handles that, but if you wrap an older copy, confirm with a fresh `drafts?q=` list
  instead of trusting an exception.
- **To send a draft someone already approved, send that draft by id, not with `send`.** `send` builds a new
  message from your local copy and leaves the approved draft sitting in Drafts. With the compose token,
  `POST drafts/send {"id": "<draft id>"}` sends exactly what was approved and removes the draft. A draft id
  (`r...`) is not a message id. There is no CLI verb for this; import `mail.py` and call `gmail()`.

## Configuration

Nothing about mailboxes or vaults is hard-coded. Set these in your shell or service environment:

| Variable | Meaning | Default |
|---|---|---|
| `MAIL_MAILBOXES` | Comma list of mailbox keys you use | `me,partner` |
| `MAIL_DEFAULT_MAILBOX` | Used when `--mailbox` is omitted | first of the list |
| `MAIL_OP_VAULT` | 1Password vault holding the items below | `your-vault` |
| `MAIL_OP_CLIENT_ITEM` | 1Password item with the Google OAuth client | `Mail Google OAuth Client` |
| `MAIL_OP_TOKEN_FILE` | Optional env file with `OP_SERVICE_ACCOUNT_TOKEN=...` | `~/.config/mail/op-token.env` |

`--mailbox me` is a key, not an address. The address comes from whichever Google account consents when
you run `auth`.

## How it authenticates

- **Client:** a Desktop-type OAuth client in a Google Cloud project with the Gmail API enabled. Store it
  in 1Password as `op://[your-vault]/[client item]/credential` (client id) and
  `op://[your-vault]/[client item]/client secret`. Credentials come from the secrets manager at run time and are never
  written to disk or printed. The service-account token for `op` is loaded from the environment or from
  the env file above.
- **Per-mailbox tokens, two, deliberately separate and never widened into one:**
  - `<Name> - Gmail Compose Refresh Token`, scope `gmail.compose`: create and update drafts and send,
    **cannot read the inbox**. Used by `draft` and `send`.
  - `<Name> - Gmail Read Refresh Token`, scope `gmail.readonly`: search and read the whole mailbox,
    **cannot send, delete, label or mark read**. Used by `search` and `read`.
  A draft lane that can also read, or a read lane that can also send, is a bigger blast radius for no gain.
  The read lane is read-only by scope on purpose: an agent reading alerts must not change what you see as
  unread.
- Keep 1Password item titles free of parentheses; `op://` secret references reject `(` and `)`.
- A third scope, `drive` (`drive.file`, only files the app creates), exists for tools that need a folder.

### Adding a mailbox: `auth`

One command per scope. It starts a loopback listener on a free port, prints the consent URL, waits for
the click, exchanges the code, checks the grant carries the requested scope **and came from the expected
address**, and stores the refresh token over stdin (never argv, never the screen). A wrong-account or
declined consent stores nothing.

```bash
python3 tools/mail/mail.py auth --scope compose --mailbox me --login-hint you@example.com
python3 tools/mail/mail.py auth --scope read    --mailbox me --login-hint you@example.com
```

The mailbox owner clicks **Allow** once per scope. That click is the only human step and it cannot be
removed. Pass `--no-open` to print the URL instead of opening a browser (useful to open it in a specific
browser profile). `--timeout` defaults to 900 seconds. Add the key to `MAIL_MAILBOXES` first.

`auth --local` writes the refresh token to `~/.config/mail/tokens/<mailbox>-<scope>.token` (mode 600) on
this machine instead of 1Password, and every command checks that file **before** 1Password. Use it for a
mailbox that must not sit in a shared vault.

## Safety behaviour built in

- **Check the mailbox you asked for.** Searching the wrong mailbox fails silently as a clean
  `-- 0 message(s)`, which reads as "that email does not exist". Always pass `--mailbox` explicitly when
  you have more than one, and treat a zero-result search as not proof of absence. Gmail message ids are
  mailbox-scoped, so an id copied from another mailbox 404s.
- **Gmail 429: one attempt after "Retry after", never a loop.** Gmail's per-user 429 answers
  `Retry after T`, and any call for that mailbox before T pushes T out about 15 minutes, from whichever
  agent or job makes it. On 2026-11-05 a two-minute poller plus agents retrying early kept one mailbox
  locked for more than seven hours. Since then `gmail()` writes the first 429's T to
  `~/.local/state/mail/<mailbox>.retry-after` and refuses every later call for that mailbox on the same
  machine until T passes. The guard is per machine. On a 429, schedule exactly one attempt after T. Never
  wrap `mail.py` in a retry loop.
- **Hung secrets-manager reads fail loud.** `op read` has a 60-second timeout and exits with a message
  instead of hanging a scheduled job.
- **Transient token errors.** `token mint failed (503): internal_failure` is a transient Google error, not
  a dead token. Retry the call once, a few seconds later.
- **Drafts by default.** Client-facing sends are an outward action. Draft first, let a person review and
  send, and use `send` only on explicit instruction. A send does not consume a staged draft, so if you
  drafted first and then send, delete the draft or it can go out twice.
- **Threaded replies.** The compose token cannot read, so `draft` cannot attach to a thread by itself. To
  reply inside a thread, build the message yourself with the read token's `threadId` plus `In-Reply-To`
  and `References` set to the original's `Message-ID`. A `References` header read back from `format=raw`
  can be folded across lines, and Python's `EmailMessage` rejects linefeeds in headers, so collapse
  whitespace (`" ".join(s.split())`) before setting it.
- **Inline images** are built as a `multipart/related` part with `cid:` references. An image copied out of
  another Gmail draft keeps a URL that renders only for the sender, so check a sent message's `<img src>`
  before calling it delivered.

## Platform notes

Google has announced that AI agents and similar access tools must eventually reach Gmail through
Google's own Workspace MCP servers rather than the REST API. Check the current guidance for your
account tier before building on this. If you move to the MCP server, note that it offered search, read
and draft tools but no send, so the human taps Send in Gmail.

This tool does not cover labels, filters, marking read, or any inbox triage. It searches, reads and
drafts (and sends, if you choose to).
