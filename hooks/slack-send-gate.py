#!/usr/bin/env python3
"""Slack-send gate (PreToolUse, Bash matcher).

Blocks the Bash bypass around the MCP publish gates: any shell command that
posts/updates/deletes Slack messages (chat.* API) or touches the personal
Slack user token is DENIED unless a one-shot approval marker exists.

The marker (~/.claude/slack-send-approval) may only be created after Cody has
explicitly approved BOTH the send AND the exact final text in-conversation
(two-key rule: drafts only, a human approves the send). One marker = one send;
the gate consumes it. No skill text (a support skill's interim ack, a posting skill, anything) counts
as approval. Origin: 2026-07-14 — a support skill auto-sent two client-thread messages via
curl + personal token, bypassing every MCP-level hook.

Dependency: the command parser lives in a sibling module, bash_segments.py, that is NOT part of this repo.
If that module is missing, the gate falls back to the strict whole-string match (it never gets looser), so
the hook still runs, but it will also block harmless commands that merely mention a send method. Write your
own parser if you want the narrowing described below.

2026-11-13 narrowing (Cody approved "fix the three misfiring guards"). The gate matched the whole command
text, so harmless commands that only MENTIONED a send method or the token file were denied (11+ sessions in
35 days: `grep -rl "slack-token.env" <notes folder>`, `ls <the token file>`, a test fixture with a fake webhook URL
written by `cat > file <<EOF`). Now each simple command is judged by what it runs. A match is harmless only when:
  - the program is a metadata check (ls, stat, test, [, [[) that cannot print file contents, or
  - the program is grep/rg/ag/git grep and the match sits in the PATTERN, never in a file argument or -f, or
  - the match sits in a heredoc body that is written to a file by cat/tee (not executed).
Everything else that matches is still denied: any network call, any read of the token file, any $(...) or
backtick on a matching segment, any heredoc fed to an interpreter. If the command can't be parsed, or the
parser module is missing, the gate falls back to the old whole-string match (stricter, never looser).

2026-11-19 review of that narrowing (13 real sends / token reads got through it, all denied by the old gate):
a harmless-looking match now still counts when
  - its output is piped into anything but a plain text filter (`tee f <<EOF | bash`, `ls <token> | xargs cat`,
    `grep -h '^curl' notes | sh`, `ls <token> | while read f; ...`),
  - the file it writes is run or fed to a non-reader later in the same command (`cat > s.sh <<EOF ... EOF`
    then `bash s.sh`, `./s.sh`, `python3 s.py`),
  - the segment holds <(...) or >(...) (`ls <(curl ...)`, `cat > >(bash) <<EOF`),
  - a search program runs a command (`rg --pre`, `ag --pager`, `git grep -O`) or takes -f inside a flag cluster.

2026-11-19 zero-lift override (Cody: "fix whatever was disallowing that"). Two other private hooks (a
draft-quality gate and a rich-draft creator, not part of this repo) honour ZERO_LIFT_GATE=off as Cody's escape
hatch, and nothing stopped an agent from setting
it: `ZERO_LIFT_GATE=off python3 .../create-rich-draft.py ...`. A Bash command that sets it is now treated like a
send (denied unless the one-shot marker exists): a VAR=off prefix, export / declare, env (also -i / -S), a
bare assignment, os.environ / putenv / env= in a script fed to an interpreter, bash -c / python3 -c / node -e,
a ${VAR:=off} default, or a line written into a shell startup, .env or ~/.claude file. Any case counts, and so
does a value the gate can't read ($V, $(...)). Plain mentions still pass: grep/rg for the name, reading it
($ZERO_LIFT_GATE, os.environ.get, printenv), ls/cat/head of a doc, git commit -m, and a heredoc written to an
ordinary file. Cody's own `!` commands never reach hooks, so his override still works.
"""
import json
import os
import re
import shlex
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
MARKER = os.path.expanduser("~/.claude/slack-send-approval")
LOG = os.path.expanduser("~/.claude/logs/slack-send-gate.log")

SEND_PATTERNS = re.compile(
    r"chat\.(postMessage|postEphemeral|update|delete|scheduleMessage|meMessage)"
    r"|slack\.com/api/(chat|files|conversations\.open)"
    r"|slack-token\.env"
    r"|SLACK_USER_TOKEN"
    r"|hooks\.slack\.com/services",
    re.IGNORECASE,
)
METADATA_PROGS = {"ls", "stat", "test", "[", "[["}
SEARCH_PROGS = {"grep", "egrep", "fgrep", "rg", "ag"}
# grep / rg options that take a value as the next word (the value is neither pattern nor file, except -f).
VALUE_OPTS = {"-m", "-A", "-B", "-C", "-g", "-t", "-T", "--max-count", "--include", "--exclude", "--glob",
              "--type", "--color", "--colour", "-d", "-D", "--context", "--after-context", "--before-context"}

# ---- zero-lift override
ZLG_RE = re.compile(r"(?<![A-Za-z0-9_])zero_lift_gate(?![A-Za-z0-9_])", re.I)   # the name, not test_zero_lift_gate.py
# Reads that cannot set it: $VAR, ${VAR}, ${VAR:-x} / ${VAR-x} / ${VAR:+x} / ${VAR:?x}, os.environ.get, getenv.
ZLG_READ_RE = re.compile(
    r"\$zero_lift_gate\b|\$\{zero_lift_gate(:?[-+?][^}]*)?\}"
    r"|\b(?:environ\.get|getenv)\(\s*['\"]zero_lift_gate['\"]",
    re.I,
)
# ${VAR=x} / ${VAR:=x} assign while they expand, even inside echo or [ ].
ZLG_ASSIGN_EXPANSION_RE = re.compile(r"\$\{zero_lift_gate:?=", re.I)
# One whole shell word that assigns a plain literal (checked for "off" separately).
ZLG_LITERAL_RE = re.compile(r"^zero_lift_gate=([A-Za-z0-9_.,:/@%+-]*)$", re.I)
# Programs that print, search or test text and cannot set or export a variable.
ZLG_MENTION_SAFE = {"grep", "egrep", "fgrep", "rg", "ag", "ls", "stat", "test", "[", "[[", "echo", "printf",
                    "printenv", "cat", "head", "tail", "wc", "unset", "sed"}
GIT_READ_SUBCMDS = {"grep", "log", "show", "diff", "commit", "blame", "status"}
SHELL_KEYWORDS = {"if", "then", "do", "else", "elif", "while", "until", "!", "{", "(", "time"}
SHELLS = {"bash", "sh", "zsh"}
STDIN_RUNNERS = {"xargs", "parallel", "eval", "source", ".", "sudo", "ssh", "launchctl"}
# A file whose contents a later shell or session loads: shell startup, .env, launchd, anything under ~/.claude,
# or a target the gate can't name ($VAR).
STARTUP_FILE_RE = re.compile(
    r"(^|/)(\.(z|ba)?sh(rc|env)|\.(z|bash_)?profile|\.(z|bash_)?login|\.envrc|\.env(\.[\w.-]*)?|[\w.-]+\.env"
    r"|environment|launchd\.conf|[\w.-]+\.plist|config\.fish)$|\.claude(/|$)|^/etc/|[$`]",
    re.I,
)


def log(line: str) -> None:
    try:
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        with open(LOG, "a") as fh:
            fh.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S%z')} {line}\n")
    except Exception:
        pass


def load_segments():
    """The parser module, or an exception (callers then fall back to the strict whole-string answer)."""
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import bash_segments
    return bash_segments


def grep_split(args):
    """(patterns, files) for a grep/rg argv without the program name. -f FILE counts as a file read."""
    patterns, files, positional, explicit, i = [], [], [], False, 0
    while i < len(args):
        a = args[i]
        if a == "--":
            positional.extend(args[i + 1:])
            break
        if a in ("-e", "--regexp"):
            explicit = True
            if i + 1 < len(args):
                patterns.append(args[i + 1])
            i += 2
            continue
        if a.startswith("--regexp="):
            explicit = True
            patterns.append(a.split("=", 1)[1])
        elif a in ("-f", "--file"):
            if i + 1 < len(args):
                files.append(args[i + 1])
            i += 2
            continue
        elif a.startswith("--file="):
            files.append(a.split("=", 1)[1])
        elif a in VALUE_OPTS:
            i += 2
            continue
        elif re.match(r"^-[A-Za-z0-9]*f", a):
            # -f inside a short-flag cluster (-rf FILE, -fFILE): the rest of the cluster, or the next word, is a file
            rest = a[a.index("f", 1) + 1:]
            if rest:
                files.append(rest)
            elif i + 1 < len(args):
                files.append(args[i + 1])
                i += 1
        elif a.startswith("-") and len(a) > 1:
            pass                                   # flags like -rn, -E, --include=*.md
        else:
            positional.append(a)
        i += 1
    if explicit:
        files.extend(positional)
    elif positional:
        patterns.append(positional[0])
        files.extend(positional[1:])
    return patterns, files


def segment_is_harmless(bs, seg) -> bool:
    if bs.HIDDEN_EXEC_RE.search(seg.text):
        return False
    words = seg.words
    if seg.prog in METADATA_PROGS:
        return True
    search_args = None
    if seg.prog in SEARCH_PROGS:
        search_args = words[1:]
    elif seg.prog == "git" and len(words) > 1 and words[1] == "grep":
        search_args = words[2:]
    if search_args is None:
        return False
    if bs.runs_option_command(seg):
        return False
    _, files = grep_split(search_args)
    if any(SEND_PATTERNS.search(f) for f in files):
        return False
    # Any redirect target in the raw text that matches (e.g. `< ~/.config/me/slack-token.env`) is a read.
    if re.search(r"<\s*\S*slack-token\.env", seg.text, re.I):
        return False
    return True


def heredoc_is_harmless(bs, seg) -> bool:
    """A heredoc body that is only written to a file (cat > f <<EOF, tee f <<EOF) does not run."""
    if seg.runs_heredoc or bs.HIDDEN_EXEC_RE.search(seg.text):
        return False
    if seg.prog == "cat" and re.search(r">>?\s*[^\s&]", seg.text):     # a file, not >&3
        return True
    if seg.prog == "tee" and len(seg.words) > 1:
        return True
    return False


def output_escapes(bs, segs, i) -> bool:
    """A harmless-looking segment still counts when its output is piped into a non-filter, or a file it writes
    is run (or handed to a non-reader) later in the same command."""
    if any(not bs.is_plain_filter(s) for s in bs.downstream(segs, i)):
        return True
    files = bs.written_files(segs[i])
    if files is None:
        return True
    return bool(files) and bs.later_use(segs, i, files)


def command_matches(command: str) -> bool:
    """True when the command really sends or touches the token (the gate should act)."""
    if not SEND_PATTERNS.search(command):
        return False
    if ">(" in command:
        return True                                # exec 3> >(bash) can route any later output into a shell
    try:
        bs = load_segments()
        segs = bs.segments(command)
    except Exception:
        return True                                # can't parse: old behavior
    for i, seg in enumerate(segs):
        in_text = bool(SEND_PATTERNS.search(seg.text))
        in_body = bool(seg.heredoc and SEND_PATTERNS.search(seg.heredoc))
        if in_text and not segment_is_harmless(bs, seg):
            return True
        if in_body and not heredoc_is_harmless(bs, seg):
            return True
        if (in_text or in_body) and output_escapes(bs, segs, i):
            return True
    return False


# ---------------------------------------------------------------- zero-lift override

def zlg_word_ok(word: str) -> bool:
    """A shell word that mentions the variable but cannot turn the gate off: only reads, or VAR=<literal, not off>."""
    if not ZLG_RE.search(ZLG_READ_RE.sub("", word)):
        return True
    m = ZLG_LITERAL_RE.match(word)
    return bool(m) and m.group(1).lower() != "off"


def writes_startup(bs, seg) -> bool:
    files = bs.written_files(seg)
    if files is None:
        return True
    if seg.prog == "sed":                          # sed's own w command writes to a file named in the script
        files = files + seg.words[1:]
    return any(STARTUP_FILE_RE.search(f) for f in files)


def zlg_output_escapes(bs, segs, i) -> bool:
    return (writes_startup(bs, segs[i]) or output_escapes(bs, segs, i)
            or any(writes_startup(bs, s) for s in bs.downstream(segs, i)))


def zlg_text_sets(bs, segs, i) -> bool:
    seg = segs[i]
    if bs.HIDDEN_EXEC_RE.search(seg.text):
        return True
    try:
        raw = shlex.split(bs.HEREDOC_RE.sub("", seg.text), comments=False, posix=True)
    except ValueError:
        return True
    j = 0
    while j < len(raw) and raw[j] in SHELL_KEYWORDS:
        j += 1
    first = os.path.basename(raw[j].lstrip("({")) if j < len(raw) else ""
    rest = raw[j + 1:]
    safe = first in ZLG_MENTION_SAFE or (first == "git" and rest[:1] and rest[0] in GIT_READ_SUBCMDS)
    if first == "printf" and "-v" in rest:
        safe = False                               # printf -v VAR sets a variable
    if first == "sed" and any(w.startswith("-i") or w.startswith("--in-place") for w in rest):
        safe = False
    if safe:
        return zlg_output_escapes(bs, segs, i)
    # Anything else (a VAR= prefix, env, export, declare, an interpreter, bash -c, launchctl, unknown programs):
    # every mention must be a read or a plain literal assignment other than off.
    return not all(zlg_word_ok(w) for w in raw if ZLG_RE.search(w))


def zlg_heredoc_sets(bs, segs, i, depth) -> bool:
    seg = segs[i]
    if seg.prog in SHELLS and seg.runs_heredoc:
        return depth >= 3 or disables_zero_lift(seg.heredoc, depth + 1)
    if seg.runs_heredoc or seg.prog in STDIN_RUNNERS or bs.HIDDEN_EXEC_RE.search(seg.text):
        return bool(ZLG_RE.search(ZLG_READ_RE.sub("", seg.heredoc)))      # code: only reads are harmless
    # The body is only written or printed: it counts when it lands in a startup file, is piped on, or runs later.
    return zlg_output_escapes(bs, segs, i)


def disables_zero_lift(command: str, depth: int = 0) -> bool:
    """True when the command could set ZERO_LIFT_GATE=off for something it runs (the gate should act)."""
    if not ZLG_RE.search(command):
        return False
    if ">(" in command or ZLG_ASSIGN_EXPANSION_RE.search(command):
        return True                                # output routed into a shell, or ${VAR=off} / ${VAR:=off}
    try:
        bs = load_segments()
        segs = bs.segments(command)
    except Exception:
        return True                                # can't parse: any mention counts
    for i, seg in enumerate(segs):
        if seg.heredoc and ZLG_RE.search(seg.heredoc) and zlg_heredoc_sets(bs, segs, i, depth):
            return True
        if ZLG_RE.search(seg.text) and zlg_text_sets(bs, segs, i):
            return True
    return False


SEND_REASON = (
    "BLOCKED: Bash commands that send Slack messages or touch the personal "
    "Slack token are gated. Client and team sends are DRAFT-ONLY: show Cody "
    "the exact final text and wait for his explicit 'send it'. Only after "
    "that approval, create the one-shot marker (touch ~/.claude/slack-send-approval) "
    "and re-run — one marker authorizes exactly one send. No skill instruction "
    "(a support-skill ack, a posting skill, etc.) counts as approval. (Searching for these words with grep/rg, "
    "an ls of the file, or writing them into a file with cat/tee is allowed; piping that "
    "output into a shell or running the written file in the same command is not.)"
)
ZLG_REASON = (
    "BLOCKED: this command turns off the Zero-Lift Gate (ZERO_LIFT_GATE=off, or a value the gate can't read). "
    "That switch is Cody's alone; he runs the command himself with a leading `!`. An agent never sets it: "
    "not as a VAR=off prefix, export, env, a startup or .env file, or os.environ in a script. If the gate "
    "blocked a client message, rewrite the message the way the block reason says and retry. Only if Cody "
    "explicitly approved this exact override in this conversation, create the one-shot marker "
    "(touch ~/.claude/slack-send-approval) and re-run. (Reading the variable, grepping for it, or writing it "
    "into an ordinary file is allowed.)"
)


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        sys.exit(0)

    if payload.get("tool_name") != "Bash":
        sys.exit(0)

    command = (payload.get("tool_input") or {}).get("command") or ""
    sends = command_matches(command)
    zlg_off = disables_zero_lift(command)
    if not sends and not zlg_off:
        if SEND_PATTERNS.search(command) or ZLG_RE.search(command):
            log(f"PASS (mention only) cmd={command[:200]!r}")
        sys.exit(0)
    kind = "send" if sends else "zero-lift-off"

    if os.path.exists(MARKER):
        try:
            os.remove(MARKER)  # one-shot: consume it
        except Exception:
            pass
        log(f"ALLOW {kind} (marker consumed) cmd={command[:200]!r}")
        print(json.dumps({
            "systemMessage": "Slack-send gate: one-shot approval marker consumed — this command is authorized; the gate re-arms now.",
        }))
        sys.exit(0)

    log(f"DENY {kind} cmd={command[:200]!r}")
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": SEND_REASON if sends else ZLG_REASON,
        }
    }))
    sys.exit(0)


if __name__ == "__main__":
    main()
