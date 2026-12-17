#!/usr/bin/env python3
"""mail — an email lane for agents. Gmail API via a secrets manager, no browser, no MCP.

Writes (drafts + send) and reads (search + read) a Gmail/Workspace mailbox using
per-mailbox OAuth refresh tokens kept in 1Password (or a local 0600 file). Two
tokens, two scopes, deliberately separate so a write never rides a read grant or
vice versa:

    mail draft  --to you@example.com --subject "..." --body-file msg.txt
    mail send   --to client@example.com --subject "..." --body "one-liner"
    mail search --query "from:alerts@example.com newer_than:14d" [--max 25] [--json]
    mail read   --id <message id> [--thread] [--json]
    mail check  [--scope read]      # proves a token lane end-to-end
    mail auth   --scope read        # one consent click -> token stored

Configuration (environment variables, all optional except the vault):

    MAIL_MAILBOXES         comma list of mailbox keys you use, default "me,partner"
    MAIL_DEFAULT_MAILBOX   default for --mailbox, default "me"
    MAIL_OP_VAULT          1Password vault holding the items below
    MAIL_OP_CLIENT_ITEM    1Password item holding the Google OAuth client
                           (fields: "credential" = client id, "client secret")
    MAIL_OP_TOKEN_FILE     optional env file containing OP_SERVICE_ACCOUNT_TOKEN=...

Mailbox keys resolve to 1Password items in that vault by convention
(title-cased mailbox key):

    "<Name> - Gmail Compose Refresh Token"     scope gmail.compose   (draft/send)
    "<Name> - Gmail Read Refresh Token"        scope gmail.readonly  (search/read)

Adding a mailbox or a scope = `mail auth` + one consent click with your own
Google OAuth client. See tools/mail/README.md.

No secrets are ever printed. Exit non-zero on any failure.
"""
import argparse
import base64
import http.server
import re
import json
import mimetypes
import os
import secrets
import subprocess
import sys
import urllib.parse
import urllib.request
from email.message import EmailMessage

VAULT = os.environ.get("MAIL_OP_VAULT", "your-vault")
CLIENT_ITEM = os.environ.get("MAIL_OP_CLIENT_ITEM", "Mail Google OAuth Client")
# Mailbox keys you use, from configuration, never hard-coded to real people or addresses.
MAILBOXES = [m.strip().lower() for m in os.environ.get("MAIL_MAILBOXES", "me,partner").split(",") if m.strip()]
DEFAULT_MAILBOX = os.environ.get("MAIL_DEFAULT_MAILBOX", MAILBOXES[0] if MAILBOXES else "me")
OP_CANDIDATES = ["/opt/homebrew/bin/op", "op"]
TOKEN_ENV_FILES = [f for f in [os.environ.get("MAIL_OP_TOKEN_FILE"),
                               os.path.expanduser("~/.config/mail/op-token.env")] if f]
# scope key -> (1Password item suffix, Google scope URL)
SCOPES = {
    "compose": ("Gmail Compose Refresh Token", "https://www.googleapis.com/auth/gmail.compose"),
    "read": ("Gmail Read Refresh Token", "https://www.googleapis.com/auth/gmail.readonly"),
    # drive.file = only files and folders this app creates; never the whole Drive.
    "drive": ("Google Drive File Refresh Token", "https://www.googleapis.com/auth/drive.file"),
}
COMMAND_SCOPE = {"draft": "compose", "send": "compose", "search": "read", "read": "read"}


def _op_bin():
    for c in OP_CANDIDATES:
        try:
            subprocess.run([c, "--version"], capture_output=True, check=True)
            return c
        except (FileNotFoundError, subprocess.CalledProcessError):
            continue
    sys.exit("mail: 1Password CLI (op) not found")


def _op_env():
    env = dict(os.environ)
    # Without these, `op` probes the 1Password desktop app's group container on every run. Under launchd that
    # raises macOS's "would like to access data from other apps" prompt and the read hangs until someone clicks
    # (2026-12-09: a background listener sat down for an hour behind it). Set both here for every caller.
    env.setdefault("OP_LOAD_DESKTOP_APP_SETTINGS", "false")
    env.setdefault("OP_CACHE", "false")
    if not env.get("OP_SERVICE_ACCOUNT_TOKEN"):
        for f in TOKEN_ENV_FILES:
            try:
                for line in open(f):
                    if line.startswith("OP_SERVICE_ACCOUNT_TOKEN="):
                        env["OP_SERVICE_ACCOUNT_TOKEN"] = line.split("=", 1)[1].strip()
                        break
            except OSError:
                continue
            if env.get("OP_SERVICE_ACCOUNT_TOKEN"):
                break
    return env


def op_read(ref):
    # Under launchd `op read` can hang forever (2026-11-15: a daily job sat 24 h on the Gmail
    # refresh-token read, and launchd skipped the next run because the first never exited). Fail loud instead.
    try:
        out = subprocess.run([_op_bin(), "read", ref], capture_output=True,
                             text=True, env=_op_env(), timeout=60)
    except subprocess.TimeoutExpired:
        sys.exit(f"mail: op read timed out after 60 s for {ref} (1Password CLI hung; retry, or check `op whoami`)")
    if out.returncode != 0:
        sys.exit(f"mail: op read failed for {ref}: {out.stderr.strip()}")
    return out.stdout.strip()


def op_store(title, secret, notes):
    """Create or update an API Credential item. The secret travels on stdin as a
    JSON template, never on argv (argv is visible to other local processes)."""
    got = subprocess.run([_op_bin(), "item", "get", title, "--vault", VAULT, "--format", "json"],
                         capture_output=True, text=True, env=_op_env())
    if got.returncode == 0:
        item = json.loads(got.stdout)
        for f in item.get("fields", []):
            if f.get("id") == "credential":
                f["value"] = secret
            elif f.get("id") == "notesPlain":
                f["value"] = notes
        cmd = [_op_bin(), "item", "edit", title, "--vault", VAULT]
    else:
        item = {"title": title, "category": "API_CREDENTIAL", "fields": [
            {"id": "credential", "type": "CONCEALED", "label": "credential", "value": secret},
            {"id": "notesPlain", "type": "STRING", "purpose": "NOTES",
             "label": "notesPlain", "value": notes}]}
        cmd = [_op_bin(), "item", "create", "--vault", VAULT, "-"]
    out = subprocess.run(cmd, input=json.dumps(item), capture_output=True, text=True, env=_op_env())
    if out.returncode != 0:
        sys.exit(f"mail: 1Password write failed for '{title}': {out.stderr.strip()[:300]}")
    return "updated" if got.returncode == 0 else "created"


def token_item(mailbox, scope):
    return f"{mailbox.title()} - {SCOPES[scope][0]}"


def _token_post(fields):
    try:
        with urllib.request.urlopen(urllib.request.Request(
                "https://oauth2.googleapis.com/token",
                data=urllib.parse.urlencode(fields).encode())) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f"mail: token mint failed ({e.code}): {e.read().decode()[:300]}")


def _client():
    return (op_read(f"op://{VAULT}/{CLIENT_ITEM}/credential"),
            op_read(f"op://{VAULT}/{CLIENT_ITEM}/client secret"))


# Machine-local tokens (`auth --local`): for mailboxes that must not sit in the shared
# vault (e.g. a partner's mailbox, readable on their machine only). Checked before 1Password.
LOCAL_TOKEN_DIR = os.path.expanduser("~/.config/mail/tokens")


def _local_token_path(mailbox, scope):
    return os.path.join(LOCAL_TOKEN_DIR, f"{mailbox.lower()}-{scope}.token")


def access_token(mailbox, scope="compose"):
    local = _local_token_path(mailbox, scope)
    if os.path.exists(local):
        refresh = open(local).read().strip()
    else:
        refresh = op_read(f"op://{VAULT}/{token_item(mailbox, scope)}/credential")
    cid, csec = _client()
    token = _token_post({"client_id": cid, "client_secret": csec,
                         "refresh_token": refresh, "grant_type": "refresh_token"})["access_token"]
    _TOKEN_MAILBOX[token] = mailbox.lower()
    return token


# Gmail's per-user 429 says "Retry after T", and ANY call for that mailbox before T pushes
# T out about 15 minutes, whichever agent or job makes it. On 2026-11-05 a 2-minute poller
# plus agents retrying early kept one mailbox locked for 7+ hours. So the first 429 is
# written down here and every later call on this machine refuses locally until T passes.
BACKOFF_DIR = os.path.expanduser("~/.local/state/mail")
_TOKEN_MAILBOX = {}
_RETRY_AFTER = re.compile(r"Retry after (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z)")


def _backoff_path(mailbox):
    return os.path.join(BACKOFF_DIR, f"{mailbox}.retry-after")


def _active_backoff(mailbox):
    """The stored 'Retry after' string for this mailbox if it is still in the future."""
    from datetime import datetime, timezone
    try:
        with open(_backoff_path(mailbox)) as f:
            stamp = f.read().strip()
        until = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except (OSError, ValueError):
        return None
    return stamp if datetime.now(timezone.utc) < until else None


def _record_backoff(mailbox, body):
    match = _RETRY_AFTER.search(body)
    if not mailbox or not match:
        return
    os.makedirs(BACKOFF_DIR, exist_ok=True)
    with open(_backoff_path(mailbox), "w") as f:
        f.write(match.group(1) + "\n")


def gmail(method, path, token, payload=None):
    mailbox = _TOKEN_MAILBOX.get(token)
    waiting = _active_backoff(mailbox) if mailbox else None
    if waiting:
        sys.exit(f"mail: Gmail API {method} {path} failed (429): not sent, {mailbox} is rate-limited. "
                 f"Retry after {waiting} (UTC). Any call before then extends Gmail's lockout, so make ONE "
                 f"attempt after it, never a retry loop.")
    req = urllib.request.Request(
        f"https://gmail.googleapis.com/gmail/v1/users/me/{path}",
        data=json.dumps(payload).encode() if payload is not None else None,
        method=method,
        headers={"Authorization": f"Bearer {token}",
                 "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            raw = r.read()
            # drafts.delete answers 204 with an empty body; json.load raised on it,
            # so a delete that worked looked like a failure (2026-12-10).
            return json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        if e.code == 429:
            _record_backoff(mailbox, body)
        sys.exit(f"mail: Gmail API {method} {path} failed ({e.code}): {body[:300]}")


def build_raw(args):
    msg = EmailMessage()
    msg["To"] = ", ".join(args.to)
    if args.cc:
        msg["Cc"] = ", ".join(args.cc)
    msg["Subject"] = args.subject
    body = open(args.body_file).read() if args.body_file else args.body
    html = open(args.html_file).read() if args.html_file else None
    if body is None and html is None:
        sys.exit("mail: provide --body, --body-file or --html-file")
    if body is None:
        body = html_to_text(html)
    msg.set_content(body)
    if html is not None:
        msg.add_alternative(html, subtype="html")
    for path in getattr(args, "attach", None) or []:
        if not os.path.isfile(path):
            sys.exit(f"mail: attachment not found: {path}")
        ctype, _ = mimetypes.guess_type(path)
        maintype, subtype = (ctype or "application/octet-stream").split("/", 1)
        with open(path, "rb") as f:
            msg.add_attachment(f.read(), maintype=maintype, subtype=subtype,
                               filename=os.path.basename(path))
    raw = msg.as_bytes()
    if len(raw) > 20 * 1024 * 1024:
        sys.exit(f"mail: message is {len(raw)} bytes with attachments; Gmail's limit is 25 MB encoded")
    return base64.urlsafe_b64encode(raw).decode()


def html_to_text(html):
    """Plain-text fallback for a multipart/alternative body. Not a renderer."""
    t = re.sub(r"(?is)<(script|style).*?</\1>", "", html)
    t = re.sub(r"(?i)<li[^>]*>", "\n- ", t)
    t = re.sub(r"(?i)<br\s*/?>", "\n", t)
    t = re.sub(r"(?i)</(p|div|h[1-6]|ul|ol|li|tr)>", "\n", t)
    t = re.sub(r"<[^>]+>", "", t)
    t = (t.replace("&nbsp;", " ").replace("&amp;", "&")
          .replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"'))
    t = re.sub(r"\n{3,}", "\n\n", t)
    return "\n".join(line.strip() for line in t.splitlines()).strip() + "\n"


# --- read lane ------------------------------------------------------------
def _headers(msg):
    return {h["name"].lower(): h["value"] for h in msg.get("payload", {}).get("headers", [])}


def _b64(data):
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)).decode("utf-8", "replace")


def _body_text(payload):
    """Prefer text/plain anywhere in the MIME tree; fall back to flattened HTML."""
    found = {}

    def walk(part):
        data = part.get("body", {}).get("data")
        mime = part.get("mimeType", "")
        if data and mime in ("text/plain", "text/html") and mime not in found:
            found[mime] = _b64(data)
        for sub in part.get("parts", []) or []:
            walk(sub)

    walk(payload)
    if "text/plain" in found:
        return found["text/plain"]
    return html_to_text(found["text/html"]) if "text/html" in found else ""


def _summary(msg):
    h = _headers(msg)
    return {"id": msg["id"], "threadId": msg.get("threadId"), "date": h.get("date", ""),
            "from": h.get("from", ""), "to": h.get("to", ""), "cc": h.get("cc", ""),
            "subject": h.get("subject", ""),
            "unread": "UNREAD" in msg.get("labelIds", []), "labels": msg.get("labelIds", []),
            "snippet": msg.get("snippet", "")}


def cmd_search(args, tok):
    if not args.query:
        sys.exit("mail: --query is required (Gmail search syntax, e.g. 'from:x newer_than:7d')")
    q = urllib.parse.urlencode({"q": args.query, "maxResults": args.max})
    ids = [m["id"] for m in gmail("GET", f"messages?{q}", tok).get("messages", [])]
    meta = "format=metadata&" + "&".join(
        f"metadataHeaders={h}" for h in ("From", "To", "Cc", "Subject", "Date"))
    rows = [_summary(gmail("GET", f"messages/{i}?{meta}", tok)) for i in ids]
    if args.json:
        print(json.dumps(rows, indent=2))
        return
    for r in rows:
        print(f"{r['id']} | {r['date']} | {'UNREAD' if r['unread'] else 'read'} | "
              f"{r['from']} | {r['subject']} | {r['snippet'][:120]}")
    print(f"-- {len(rows)} message(s) for: {args.query}", file=sys.stderr)


def cmd_read(args, tok):
    if not args.id:
        sys.exit("mail: --id is required (a message id from `search`; add --thread for the whole conversation)")
    if args.thread:
        first = gmail("GET", f"messages/{args.id}?format=minimal", tok)
        msgs = gmail("GET", f"threads/{first['threadId']}?format=full", tok).get("messages", [])
    else:
        msgs = [gmail("GET", f"messages/{args.id}?format=full", tok)]
    out = [dict(_summary(m), body=_body_text(m.get("payload", {}))) for m in msgs]
    if args.json:
        print(json.dumps(out, indent=2))
        return
    # Cc is printed whenever the message has one. Without it, a reply-all looked like "To me only"
    # twice in one batch run (2026-12-03).
    for m in out:
        cc = f"Cc: {m['cc']}\n" if m.get("cc") else ""
        print(f"From: {m['from']}\nTo: {m['to']}\n{cc}Date: {m['date']}\nSubject: {m['subject']}\n"
              f"Id: {m['id']} (thread {m['threadId']})\n\n{m['body'].strip()}\n\n{'=' * 72}")


# --- consent --------------------------------------------------------------
def cmd_auth(args):
    """One consent click -> refresh token in 1Password. Loopback redirect on a
    free port (Desktop-type clients allow any), state-checked, token never printed."""
    scope_url = SCOPES[args.scope][1]
    cid, csec = _client()
    state = secrets.token_urlsafe(24)
    got = {}

    class Catch(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if qs.get("state", [""])[0] == state and ("code" in qs or "error" in qs):
                got.update({k: v[0] for k, v in qs.items()})
                page = "Done. You can close this tab." if "code" in qs else "Consent was declined."
            else:
                page = "Ignored (state mismatch)."
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(page.encode())

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", 0), Catch)
    srv.timeout = 5
    redirect = f"http://127.0.0.1:{srv.server_address[1]}/"
    params = {"client_id": cid, "redirect_uri": redirect, "response_type": "code",
              # A Drive grant also asks for the account's email (openid email): it cannot read the Gmail profile, and
              # its identity check must not depend on the Drive API answering.
              "scope": scope_url + (" openid email" if args.scope == "drive" else ""),
              "access_type": "offline", "prompt": "consent", "state": state}
    if args.login_hint:
        params["login_hint"] = args.login_hint
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode(params)
    print(f"consent URL ({args.scope}, mailbox '{args.mailbox}'):\n{url}\n"
          f"waiting up to {args.timeout}s for the click...", flush=True)
    if not args.no_open:
        subprocess.run(["open", url], check=False)
    for _ in range(max(1, args.timeout // 5)):
        srv.handle_request()
        if got:
            break
    srv.server_close()
    if "code" not in got:
        sys.exit(f"mail: no consent received ({got.get('error', 'timed out')}). Nothing stored.")
    tok = _token_post({"client_id": cid, "client_secret": csec, "code": got["code"],
                       "redirect_uri": redirect, "grant_type": "authorization_code"})
    if scope_url not in tok.get("scope", "").split() or not tok.get("refresh_token"):
        sys.exit("mail: grant came back without the requested scope or a refresh token. Nothing stored.")
    if args.scope == "drive":
        # Identity from OpenID userinfo, never from a Drive call: on 2026-12-02 a Drive about.get answered 403 right
        # after a good consent and the traceback threw the refresh token away. Store first, probe Drive after.
        req = urllib.request.Request("https://openidconnect.googleapis.com/v1/userinfo",
                                     headers={"Authorization": f"Bearer {tok['access_token']}"})
        with urllib.request.urlopen(req, timeout=30) as r:
            addr = json.loads(r.read()).get("email", "?")
    else:
        addr = gmail("GET", "profile", tok["access_token"]).get("emailAddress", "?")
    if args.login_hint and addr.lower() != args.login_hint.lower():
        sys.exit(f"mail: consent was given as {addr}, expected {args.login_hint}. Nothing stored.")
    if args.local:
        os.makedirs(LOCAL_TOKEN_DIR, mode=0o700, exist_ok=True)
        path = _local_token_path(args.mailbox, args.scope)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(tok["refresh_token"] + "\n")
        print(f"ok: stored {args.scope} token for {addr} locally at {path} (not in 1Password)")
        return
    title = token_item(args.mailbox, args.scope)
    verb = op_store(title, tok["refresh_token"],
                    f"mail {args.scope} lane for {addr}. Scope: {scope_url}. "
                    f"Client: {CLIENT_ITEM}. Minted by `mail auth`.")
    print(f"ok: {verb} '{title}' for {addr} (scope {args.scope})")
    if args.scope == "drive":
        # Probe after storing: a disabled Drive API on the client's project shows up here, with Google's own reason.
        req = urllib.request.Request("https://www.googleapis.com/drive/v3/files?pageSize=1&fields=files(id)",
                                     headers={"Authorization": f"Bearer {tok['access_token']}"})
        try:
            with urllib.request.urlopen(req, timeout=30):
                print("drive probe: ok")
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            print(f"drive probe: HTTP {e.code}: {body[:600]}")


def main():
    p = argparse.ArgumentParser(prog="mail")
    p.add_argument("command", choices=["draft", "send", "search", "read", "check", "auth"])
    p.add_argument("--mailbox", default=DEFAULT_MAILBOX,
                   help=f"mailbox key (default: {DEFAULT_MAILBOX}; configure with MAIL_MAILBOXES)")
    p.add_argument("--to", action="append", default=[])
    p.add_argument("--cc", action="append", default=[])
    p.add_argument("--subject", default="")
    p.add_argument("--body")
    p.add_argument("--body-file")
    p.add_argument("--html-file", help="HTML body; sent as multipart/alternative with a text fallback")
    p.add_argument("--attach", action="append", default=[],
                   help="draft/send: file to attach (repeat for several); content type from the extension")
    p.add_argument("--query", help="search: Gmail search syntax")
    p.add_argument("--max", type=int, default=25, help="search: max messages (default 25)")
    p.add_argument("--id", help="read: message id from search")
    p.add_argument("--thread", action="store_true", help="read: the whole conversation")
    p.add_argument("--json", action="store_true", help="search/read: machine-readable output")
    p.add_argument("--scope", choices=sorted(SCOPES), help="check/auth: which token lane (default compose)")
    p.add_argument("--login-hint", help="auth: the mailbox address expected to consent")
    p.add_argument("--timeout", type=int, default=900, help="auth: seconds to wait for the click")
    p.add_argument("--no-open", action="store_true", help="auth: print the URL, don't open a browser")
    p.add_argument("--local", action="store_true",
                   help="auth: store the token in ~/.config/mail/tokens (0600) on this machine, not 1Password")
    args = p.parse_args()
    if MAILBOXES and args.mailbox.lower() not in MAILBOXES:
        sys.exit(f"mail: unknown mailbox '{args.mailbox}'. Configured: {', '.join(MAILBOXES)} "
                 f"(set MAIL_MAILBOXES to a comma list to add more)")

    if args.command == "auth":
        args.scope = args.scope or "compose"
        return cmd_auth(args)

    scope = COMMAND_SCOPE.get(args.command) or args.scope or "compose"
    tok = access_token(args.mailbox, scope)

    if args.command == "check":
        if scope == "read":
            prof = gmail("GET", "profile", tok)
            gmail("GET", "messages?maxResults=1", tok)
            print(f"ok: read lane live for mailbox '{args.mailbox}' ({prof.get('emailAddress')}, "
                  f"{prof.get('messagesTotal', 0)} messages)")
        else:
            drafts = gmail("GET", "drafts?maxResults=1", tok)
            print(f"ok: token lane live for mailbox '{args.mailbox}' "
                  f"(drafts visible: {drafts.get('resultSizeEstimate', 0)})")
        return
    if args.command == "search":
        return cmd_search(args, tok)
    if args.command == "read":
        return cmd_read(args, tok)

    if not args.to:
        sys.exit("mail: --to is required")
    raw = build_raw(args)

    if args.command == "draft":
        d = gmail("POST", "drafts", tok, {"message": {"raw": raw}})
        print(f"draft created: id={d['id']} → https://mail.google.com/mail/u/0/#drafts")
    else:
        m = gmail("POST", "messages/send", tok, {"raw": raw})
        print(f"sent: id={m['id']}")


if __name__ == "__main__":
    main()
