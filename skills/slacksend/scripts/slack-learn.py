#!/usr/bin/env python3
"""slack-learn: what got posted vs what was drafted, for every Slack draft an agent staged.

The Slack twin of skills/email/scripts/sent-learn.py. A draft staged by /slacksend (create-rich-draft.py
records it on its own), a support or reply-drafting skill, or another agent is recorded here. Later this script finds the message a human
actually posted in that thread (Cody, or a teammate who pasted the draft), diffs it line by line, and saves the
pair privately. The diffs feed skills/slacksend/references/voice-lessons.md (and any scorecard you build
that reads kept_pct from each pair's meta.json).

  slack-learn.py record --channel C0123 [--thread 1731.123] --body-file draft.txt --source slacksend|se|respond|agent
  slack-learn.py                      # resolve every pending draft that has been posted; print the diffs
  slack-learn.py --list               # pending drafts only
  slack-learn.py pair --file <pending.json> --ts <posted ts>   # a heavy rewrite the match line missed

Read-only on Slack (conversations.replies / conversations.history with ~/.config/agents/slack-read.env).
Never posts. Pairs hold client words, so they live in your private notes folder (PRIVATE_NOTES), never the shared knowledge base.
Folders: KNOWLEDGE_BASE (default ~/knowledge-base), PRIVATE_NOTES (default ~/private-notes), SLACK_VOICE_DIR (overrides the pairs folder).
"""
import argparse, difflib, html, importlib.util, json, os, re, sys, time, urllib.parse, urllib.request
from datetime import datetime, timezone

KNOWLEDGE_BASE = os.path.expanduser(os.environ.get('KNOWLEDGE_BASE', '~/knowledge-base'))
PRIVATE_NOTES = os.path.expanduser(os.environ.get('PRIVATE_NOTES', '~/private-notes'))
ROOT = os.path.expanduser(os.environ.get('SLACK_VOICE_DIR', os.path.join(PRIVATE_NOTES, 'voice', 'slack')))
PENDING, PAIRS, DONE = (os.path.join(ROOT, d) for d in ('pending', 'pairs', 'resolved'))
READ_ENV = os.path.expanduser('~/.config/agents/slack-read.env')
MATCH_MIN = 0.35          # below this, the posted message isn't the draft
GIVE_UP_DAYS = 10         # a draft never posted after this is retired as not-sent


def _email_learn():
    p = os.path.join(KNOWLEDGE_BASE, 'skills', 'email', 'scripts', 'sent-learn.py')
    spec = importlib.util.spec_from_file_location('sent_learn', p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def slack_plain(text):
    """Slack mrkdwn to comparable plain text: <url|label> -> label, <@U1> -> @U1, entities decoded."""
    text = re.sub(r'<(https?://[^|>]+)\|([^>]+)>', r'\2', text or '')
    text = re.sub(r'<(https?://[^>]+)>', r'\1', text)
    text = re.sub(r'<[@#!]([^|>]+)(\|[^>]+)?>', r'@\1', text)
    return html.unescape(text)


def blocks_text(blocks):
    """Plain text of rich_text blocks as create-rich-draft.py sends them."""
    out = []

    def walk(el, line):
        t = el.get('type')
        if t == 'text':
            # Slack writes a styled run into the posted `text` as mrkdwn (`code`, *bold*, _italic_ outside bold as
            # _*x*_, ~strike~), so the staged side gets the same marks or every styled word reads as an edit
            # (2026-12-02: an italic "first" posted as staged came back as CHANGED).
            s, st = el.get('text', ''), el.get('style') or {}
            core = s.strip()
            if core and st:
                if st.get('code'):
                    core = f'`{core}`'
                if st.get('bold'):
                    core = f'*{core}*'
                if st.get('italic'):
                    core = f'_{core}_'
                if st.get('strike'):
                    core = f'~{core}~'
                s = s[:len(s) - len(s.lstrip())] + core + s[len(s.rstrip()):]
            line.append(s)
        elif t == 'link':
            line.append(el.get('text') or el.get('url', ''))
        elif t == 'user':
            line.append('@' + el.get('user_id', ''))
        elif t == 'emoji':
            line.append(f":{el.get('name', '')}:")
        for c in el.get('elements', []) or []:
            if t in ('rich_text_list',):
                sub = []
                walk(c, sub)
                out.append('- ' + ''.join(sub))
            else:
                walk(c, line)

    for b in blocks or []:
        if b.get('type') == 'rich_text':
            for el in b.get('elements', []):
                line = []
                walk(el, line)
                if line:
                    out.extend(''.join(line).split('\n'))
        elif b.get('type') == 'section':
            out.append((b.get('text') or {}).get('text', ''))
    return '\n'.join(out)


def record(channel, body, source, thread=None, draft_id=None):
    os.makedirs(PENDING, exist_ok=True)
    now = time.time()
    rec = dict(channel=channel, thread=thread, body=body, source=source, draft_id=draft_id,
               staged_at=now, staged_at_iso=datetime.fromtimestamp(now, timezone.utc).isoformat(timespec='seconds'))
    path = os.path.join(PENDING, f'{int(now)}-{channel}-{source}.json')
    json.dump(rec, open(path, 'w'), indent=1)
    return path


def token():
    for line in open(READ_ENV):
        if line.startswith('SLACK_READ_TOKEN='):
            return line.split('=', 1)[1].strip().strip('"\'')
    raise SystemExit(f'SLACK_READ_TOKEN missing in {READ_ENV}')


def api(method, **params):
    req = urllib.request.Request(f'https://slack.com/api/{method}?{urllib.parse.urlencode(params)}',
                                 headers={'Authorization': f'Bearer {token()}'})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.load(r)
    if not d.get('ok'):
        raise RuntimeError(f"{method}: {d.get('error')}")
    return d


def candidates(rec):
    oldest = f"{rec['staged_at'] - 5:.6f}"
    if rec.get('thread'):
        msgs = api('conversations.replies', channel=rec['channel'], ts=rec['thread'], oldest=oldest, limit=200).get('messages', [])
    else:
        msgs = api('conversations.history', channel=rec['channel'], oldest=oldest, limit=100).get('messages', [])
    return [m for m in msgs if not m.get('bot_id') and m.get('subtype') in (None, 'thread_broadcast')
            and float(m.get('ts', 0)) >= rec['staged_at'] - 5]


def resolve(rec, sl, force_ts=None):
    draft = sl.lines_of(slack_plain(rec['body']))
    best, score = None, 0.0
    for m in candidates(rec):
        sent = sl.lines_of(slack_plain(m.get('text', '')))
        s = difflib.SequenceMatcher(None, '\n'.join(draft), '\n'.join(sent)).ratio()
        if force_ts:
            if m.get('ts') == force_ts:
                best, score = (m, sent), s
                break
        elif s > score:
            best, score = (m, sent), s
    if not best:
        return None
    if score < MATCH_MIN and not force_ts:
        # A heavy rewrite also scores under MATCH_MIN (2026-12-09: a DM he rewrote to ~30% sat as "not posted yet",
        # and would have retired as not-sent). Keep the nearest post so run() can name it and offer `pair`.
        rec['_nearest'] = dict(ts=best[0].get('ts'), score=round(score, 2), user=best[0].get('user'))
        return None
    m, sent = best
    blocks, kept = sl.compare(draft, sent)
    return dict(message=m, draft=draft, sent=sent, blocks=blocks, kept=kept, match=round(score, 2))


def render(rec, r):
    L = [f"SLACK  {rec['source']} -> {rec['channel']}{' thread ' + rec['thread'] if rec.get('thread') else ''}",
         f"kept {r['kept']}% of the staged text · {len(r['blocks'])} change block(s) · posted by {r['message'].get('user')}",
         '']
    for b in r['blocks']:
        L.append(b['op'])
        for x in b['draft']:
            L.append(f'  draft: {x}')
        for x in b['sent']:
            L.append(f'  sent:  {x}')
        L.append('')
    if not r['blocks']:
        L.append('posted as staged')
    return '\n'.join(L)


def run(list_only=False):
    os.makedirs(DONE, exist_ok=True)
    files = sorted(f for f in os.listdir(PENDING) if f.endswith('.json')) if os.path.isdir(PENDING) else []
    if not files:
        print('no pending Slack drafts')
        return
    sl = _email_learn()
    for f in files:
        path = os.path.join(PENDING, f)
        rec = json.load(open(path))
        age_days = (time.time() - rec['staged_at']) / 86400
        if list_only:
            print(f"PENDING  {rec['source']} {rec['channel']} staged {rec['staged_at_iso']} ({age_days:.1f} d)")
            continue
        try:
            r = resolve(rec, sl)
        except Exception as e:
            print(f"SKIP  {f}: {e}")
            continue
        near = rec.pop('_nearest', None) if not r else None
        hint = (f"; nearest post {near['ts']} by {near['user']} scores {near['score']} < {MATCH_MIN}. A heavy rewrite? "
                f"Read it, then: slack-learn.py pair --file {f} --ts {near['ts']}") if near else ''
        if not r:
            if age_days > GIVE_UP_DAYS:
                rec['status'] = 'unmatched' if near else 'not-sent'
                json.dump(rec, open(os.path.join(DONE, f), 'w'), indent=1)
                os.remove(path)
                print(f"RETIRED  {f}: no matching post after {GIVE_UP_DAYS} days{hint}")
            else:
                print(f"PENDING  {rec['source']} {rec['channel']}: not posted yet ({age_days:.1f} d){hint}")
            continue
        save_pair(f, rec, r)


def save_pair(f, rec, r):
    """Write draft/sent/diff/meta for one resolved draft and move its record from pending/ to resolved/."""
    path = os.path.join(PENDING, f)
    day = datetime.fromtimestamp(float(r['message']['ts'])).strftime('%Y-%m-%d')
    pair = os.path.join(PAIRS, f"{day}-{rec['source']}-{rec['channel']}-{r['message']['ts'].replace('.', '')}")
    os.makedirs(pair, exist_ok=True)
    report = render(rec, r)
    for name, content in (('draft.txt', '\n'.join(r['draft'])), ('sent.txt', '\n'.join(r['sent'])), ('diff.txt', report)):
        open(os.path.join(pair, name), 'w').write(content + '\n')
    meta = dict(source=rec['source'], channel=rec['channel'], thread=rec.get('thread'), staged_at_iso=rec['staged_at_iso'],
                sent_ts=r['message']['ts'], sent_date=datetime.fromtimestamp(float(r['message']['ts']), timezone.utc).isoformat(),
                poster=r['message'].get('user'), kept_pct=r['kept'], change_blocks=len(r['blocks']), match=r['match'])
    json.dump(meta, open(os.path.join(pair, 'meta.json'), 'w'), indent=1)
    rec.pop('_nearest', None)
    rec['status'] = 'sent'
    json.dump(rec, open(os.path.join(DONE, f), 'w'), indent=1)
    os.remove(path)
    print(report)
    print(f'pair saved: {pair}\n' + '=' * 72)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd')
    r = sub.add_parser('record')
    r.add_argument('--channel', required=True)
    r.add_argument('--thread')
    r.add_argument('--body-file', required=True)
    r.add_argument('--source', default='slacksend', choices=['slacksend', 'se', 'respond', 'agent', 'other'])
    r.add_argument('--draft-id')
    p = sub.add_parser('pair', help='pair a pending draft with a post that scored under the match line (a heavy rewrite)')
    p.add_argument('--file', required=True, help='the pending record, as the PENDING line names it')
    p.add_argument('--ts', required=True, help='ts of the human post to pair it with')
    ap.add_argument('--list', action='store_true')
    a = ap.parse_args()
    if a.cmd == 'record':
        print('recorded for slack-learn:', record(a.channel, open(a.body_file).read(), a.source, a.thread, a.draft_id))
    elif a.cmd == 'pair':
        os.makedirs(DONE, exist_ok=True)
        f = os.path.basename(a.file)
        rec = json.load(open(os.path.join(PENDING, f)))
        res = resolve(rec, _email_learn(), force_ts=a.ts)
        if not res:
            raise SystemExit(f'no human post with ts {a.ts} in {rec["channel"]} after the draft was staged')
        save_pair(f, rec, res)
    else:
        run(list_only=a.list)


if __name__ == '__main__':
    main()
