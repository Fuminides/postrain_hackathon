"""Build one machine's part of the Halo trajectories: its Claude Code session logs, redacted.

    python -I build_trajectories.py --machine NAME --out DIR --terms FILE --project LABEL=DIR [--project ...]
        [--exclude SESSION_ID ...] [--descriptions FILE] [--notes FILE]

Each --project is a Claude Code project folder (~/.claude/projects/<folder>) and the label it gets in the package,
e.g. postrain_hackathon=~/.claude/projects/-home-me-Documents-GitHub-postrain-hackathon. Writes
DIR/sessions/<label>/<session>.jsonl with its subagents, DIR/sessions.tsv, DIR/redactions.json and, with --notes,
DIR/NOTES.md (what this machine's part does not hold: periods or sessions without logs).

Redacted, record by record, each leaving a placeholder in square brackets:
- the Anthropic account and organisation ids, as fields and wherever they appear in text;
- the results of Gmail, Google Calendar and Google Drive tool calls (the user's mail and files);
- e-mail addresses at real domains (also %40-encoded), except noreply ones, git@github.com and example domains;
- values of URL query parameters that carry a key, token, signature, auth user or e-mail;
- the user's global CLAUDE.md wherever Claude Code copied it into a record (it describes the machines and network);
- the terms file: one private string per line (names, hostnames, IP prefixes), matched without regard to case,
  longest first; `term => replacement` sets the placeholder; a line `! term` instead replaces the whole result of
  any tool call that contains the term (tool outputs that quoted the mailbox).
Nothing else is changed: no record is reworded, added, reordered or dropped. The terms file holds the private
strings themselves, so it stays outside git.
"""
import argparse
import collections
import json
import os
import re
import shutil
from datetime import datetime, timezone

REDACTED = '[redacted]'
PRIVATE_TOOL = re.compile(r'Gmail|Google_Calendar|Google_Drive')
PRIVATE_RESULT = "[removed: the result of a tool call that read the user's mail, calendar or files]"
QUOTED = '[removed: a tool output that quoted the user\'s mail]'
GLOBAL_CLAUDE_MD = re.compile(r"(Contents of [^\n]* \(user's private global instructions[^\n]*\n)"
                              r"(.*?)(?=\n\nContents of |</system-reminder>|\Z)", re.S)
UUID = r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}'
ID_KEYS = re.compile(r'(accountUuid|organizationUuid|owner_account_id|preCompactOrganizations)\W{1,12}(' + UUID + ')')
URL_SECRET = re.compile(r'([?&](?:[A-Za-z_]*(?:key|token|secret|signature|sig|auth|authuser|email|password)[A-Za-z_]*)=)'
                        r'([^&\s"\'\\<>]+)', re.I)
EMAIL40 = re.compile(r'[A-Za-z0-9._+-]+%40([A-Za-z0-9-]+\.)+[A-Za-z]{2,}')
EMAIL = re.compile(r'[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+\.)+[A-Za-z]{2,}')
REAL_TLDS = set('com org net ai io edu gov es eu uk de fr it co dev me info us ca au ch nl be jp cn in br mx app xyz '
                'tech cat pt se no fi dk pl ru kr sg hk tw nz ie at cz gr il biz cloud so sh gg ly to tv fm ms mail '
                'email online site'.split())
KEEP_DOMAIN = re.compile(r'(^|\.)(example\.(com|org|net)|users\.noreply\.github\.com)$', re.I)
count = collections.Counter()


def read_terms(path):
    terms, markers = [], []
    for line in open(path):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        if line.startswith('!'):
            markers.append(line[1:].strip())
            continue
        term, _, repl = (p.strip() for p in line.partition('=>'))
        terms.append((term, repl or REDACTED))
    terms.sort(key=lambda t: -len(t[0]))
    term_re = [(re.compile(re.escape(t), re.I), r) for t, r in terms]
    marker_re = re.compile('|'.join(re.escape(m) for m in markers), re.I) if markers else None
    return term_re + [(m, REDACTED) for m in ([marker_re] if marker_re else [])], marker_re


def keep_email(addr):
    local, domain = addr.rsplit('@', 1)
    if domain.rsplit('.', 1)[-1].lower() not in REAL_TLDS or KEEP_DOMAIN.search(domain):
        return True  # not an address ("fn@pytest.fixture", "x@AGENTS.md"), or a reserved one
    return local.lower() == 'noreply' or (local.lower() == 'git' and domain.lower() == 'github.com')


def scrub(s, ids, terms):
    s, n = GLOBAL_CLAUDE_MD.subn(lambda m: m.group(1) + "[removed: the user's global CLAUDE.md]", s)
    count['global_claude_md'] += n
    for v in ids:
        if v in s:
            count['id_in_text'] += s.count(v)
            s = s.replace(v, REDACTED)
    s, n = URL_SECRET.subn(lambda m: m.group(1) + REDACTED, s)
    count['url_param'] += n
    s, n = EMAIL40.subn('[email redacted]', s)
    count['email'] += n

    def mail(m):
        if keep_email(m.group(0)):
            return m.group(0)
        count['email'] += 1
        return '[email redacted]'
    s = EMAIL.sub(mail, s)
    for rx, repl in terms:
        s, n = rx.subn(repl, s)
        count['term'] += n
    return s


B64_DATA = re.compile(r'[A-Za-z0-9+/]{200,}={0,2}')  # an image's base64 payload: no term or id can be in it


def walk(x, ids, terms):
    if isinstance(x, str):
        if B64_DATA.fullmatch(x):
            count['base64_kept'] += 1
            return x
        return scrub(x, ids, terms)
    if isinstance(x, list):
        return [walk(v, ids, terms) for v in x]
    if isinstance(x, dict):
        out = {}
        for k, v in x.items():
            if k in ('accountUuid', 'organizationUuid') and v:
                count[k] += 1
                out[k] = REDACTED
            else:
                out[walk(k, ids, terms)] = walk(v, ids, terms)
        return out
    return x


def blocks(e):
    m = e.get('message')
    c = m.get('content') if isinstance(m, dict) else None
    return c if isinstance(c, list) else []


def redact_file(src, dst, ids, terms, marker):
    recs = []
    for line in open(src, errors='ignore').read().splitlines():
        try:
            recs.append(json.loads(line))
        except ValueError:
            recs.append(line)
    private_calls = {b.get('id') for e in recs if isinstance(e, dict) for b in blocks(e)
                     if isinstance(b, dict) and b.get('type') == 'tool_use' and PRIVATE_TOOL.search(str(b.get('name')))}
    with open(dst, 'w') as f:
        for e in recs:
            if isinstance(e, str):
                count['unparsed_line'] += 1
                f.write(scrub(e, ids, terms) + '\n')
                continue
            att = e.get('attachment')
            if isinstance(att, dict) and isinstance(att.get('files'), list):
                for fl in att['files']:  # the instruction files Claude Code attached; type User = the user's global ones
                    if isinstance(fl, dict) and fl.get('type') == 'User' and fl.get('content'):
                        fl['content'] = "[removed: the user's global instructions]"
                        count['global_instructions_file'] += 1
            hit = None
            for b in blocks(e):
                if isinstance(b, dict) and b.get('type') == 'tool_result':
                    if b.get('tool_use_id') in private_calls:
                        b['content'] = hit = PRIVATE_RESULT
                    elif marker and marker.search(json.dumps(b.get('content'))):
                        b['content'] = hit = QUOTED
            if hit:
                count['private_tool_result' if hit == PRIVATE_RESULT else 'quoted_private_result'] += 1
                if 'toolUseResult' in e:
                    e['toolUseResult'] = hit
            f.write(json.dumps(walk(e, ids, terms), ensure_ascii=False, separators=(',', ':')) + '\n')


def session_info(path):
    first = last = None
    models, prompts = collections.Counter(), 0
    for line in open(path, errors='ignore'):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        ts = e.get('timestamp')
        if ts:
            first, last = first or ts, ts
        m = e.get('message')
        if isinstance(m, dict) and e.get('type') == 'assistant' and m.get('model') not in (None, '<synthetic>'):
            models[m['model']] += 1
        if e.get('type') == 'user' and not e.get('isMeta') and isinstance(m, dict):
            c = m.get('content')
            if isinstance(c, list):
                if any(isinstance(b, dict) and b.get('type') == 'tool_result' for b in c):
                    continue
                c = ' '.join(b.get('text', '') for b in c if isinstance(b, dict) and b.get('type') == 'text')
            if isinstance(c, str) and c.strip() and not c.startswith(('<command', '<local-command', '<task-notification',
                                                                        '<cross-session', '<system-reminder')):
                prompts += 1
    return first or '', last or '', models, prompts


def collect_ids(dirs):
    ids = set()
    paths = [os.path.expanduser('~/.claude.json')]
    for d in dirs:
        paths += [os.path.join(dp, fn) for dp, _, fs in os.walk(d) for fn in fs if fn.endswith('.jsonl')]
    for p in paths:
        if os.path.exists(p):
            ids.update(m.group(2) for m in ID_KEYS.finditer(open(p, errors='ignore').read()))
    count['distinct_ids'] = len(ids)
    return sorted(ids) + sorted({i[:8] for i in ids})  # whole ids, then their first block wherever quoted


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--machine', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--terms', required=True)
    ap.add_argument('--project', action='append', required=True, help='LABEL=DIR')
    ap.add_argument('--exclude', action='append', default=[])
    ap.add_argument('--descriptions', help='TSV: session id (or its first 8 characters), what it did')
    ap.add_argument('--notes', help='Markdown: what this part does not hold')
    a = ap.parse_args()
    projects = dict(p.split('=', 1) for p in a.project)
    projects = {k: os.path.expanduser(v) for k, v in projects.items()}
    terms, marker = read_terms(a.terms)
    ids = collect_ids(projects.values())
    if os.path.exists(a.out):
        shutil.rmtree(a.out)
    rows = []
    for label, src in projects.items():
        for name in sorted(os.listdir(src)):
            sid = name[:-6]
            if not name.endswith('.jsonl') or sid in a.exclude:
                continue
            files = [(os.path.join(src, name), os.path.join(a.out, 'sessions', label, name))]
            sub = os.path.join(src, sid, 'subagents')
            if os.path.isdir(sub):
                files += [(os.path.join(sub, s), os.path.join(a.out, 'sessions', label, sid, 'subagents', s))
                          for s in sorted(os.listdir(sub)) if s.endswith(('.jsonl', '.meta.json'))]
            for src_f, dst_f in files:
                os.makedirs(os.path.dirname(dst_f), exist_ok=True)
                if src_f.endswith('.jsonl'):
                    redact_file(src_f, dst_f, ids, terms, marker)
                else:  # a subagent's .meta.json
                    json.dump(walk(json.load(open(src_f)), ids, terms), open(dst_f, 'w'), ensure_ascii=False)
            first, last, models, prompts = session_info(files[0][1])
            subs = [d for s, d in files[1:] if s.endswith('.jsonl')]
            for d in subs:
                models.update(session_info(d)[2])
            rows.append((first, last, label, sid, models, prompts, len(subs), os.path.getsize(files[0][1])))
    desc = {}
    if a.descriptions:
        for line in open(a.descriptions):
            if '\t' in line:
                k, v = line.rstrip('\n').split('\t', 1)
                desc[k] = v
    with open(os.path.join(a.out, 'sessions.tsv'), 'w') as f:
        f.write('machine\tstart_utc\tend_utc\tproject\tsession\tmodels (assistant turns)\ttyped_prompts\tsubagents'
                '\tbytes\twhat_it_did\n')
        for first, last, label, sid, models, prompts, n_sub, size in sorted(rows):
            ms = ' '.join(f'{k}({v})' for k, v in models.most_common())
            what = desc.get(sid, desc.get(sid[:8], ''))
            f.write(f'{a.machine}\t{first[:16]}\t{last[:16]}\t{label}\t{sid}\t{ms}\t{prompts}\t{n_sub}\t{size}\t{what}\n')
    if a.notes:
        shutil.copyfile(a.notes, os.path.join(a.out, 'NOTES.md'))
    stamp = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    json.dump({'machine': a.machine, 'built': stamp, 'sessions': len(rows), 'redactions': dict(count)},
              open(os.path.join(a.out, 'redactions.json'), 'w'), indent=1)
    print(f'{a.machine}: {len(rows)} sessions, {dict(count)}', flush=True)


if __name__ == '__main__':
    main()
