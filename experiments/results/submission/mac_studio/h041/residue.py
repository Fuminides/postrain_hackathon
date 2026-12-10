"""H041: list what could still identify the user in a built part, outside base64 runs.

    python -I residue.py DIR [WORDS_FILE]

The output prints the private strings it finds, so its first line is a marker that the terms file lists with `!`:
the build then replaces this whole tool output in the published logs.
"""
import collections, getpass, glob, json, os, re, sys
print('H041-RESIDUE-REPORT')
root = sys.argv[1]
words = [l.split('=>')[0].strip() for l in open(sys.argv[2])] if len(sys.argv) > 2 else []
B64 = re.compile(r'[A-Za-z0-9+/]{120,}={0,2}')
user = getpass.getuser()
PAT = {
    'username': re.compile(re.escape(user), re.I),
    'words': re.compile('|'.join(map(re.escape, [w for w in words if w])) or r'(?!)', re.I),
    'github_folder': re.compile(r'(?:Documents|Documentos)[/-]GitHub[/-]([\w.-]+)'),
    'claude_project_dir': re.compile(r'\.claude/projects/([\w.\[\]-]+)'),
    'github_url': re.compile(r'github\.com[/:]([\w.\[\]-]+/[\w.-]+)'),
    'hf_repo': re.compile(r'(?:huggingface\.co/(?:datasets/|spaces/)?|hf://(?:datasets/|buckets/)?|hf:)([\w\[\]-]+/[\w.-]+)'),
    'user_repo': re.compile(r'\[user\]/([\w.-]+)'),
    'email_left': re.compile(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}'),
    'ipv4': re.compile(r'\b(?!127\.0\.0\.1|0\.0\.0\.0)(?:\d{1,3}\.){3}\d{1,3}\b'),
    'ts_net_local': re.compile(r'[\w.-]+\.(?:ts\.net|local)\b'),
    'hardware': re.compile(r'(?:Serial Number|Hardware UUID|Provisioning UDID|SSID|MAC Address|Wi-?Fi)[^\n"]{0,40}', re.I),
    'orcid_phone': re.compile(r'\b\d{4}-\d{4}-\d{4}-\d{3}[\dX]\b|\+\d{2}[\d ()-]{8,}\d'),
    'git_author': re.compile(r'Author: ([^<\n\\]{1,50})'),
    'profile_field': re.compile(r'"(?:fullname|full_name|company|location|bio|blog|twitter_username|orgs|avatarUrl)"\s*:\s*[^,}]{0,60}'),
    'titles': re.compile(r'\b(?:Dr|Prof|Professor|Mr|Mrs|Ms)\.? [A-Z][a-z]+(?: [A-Z][a-z]+)?'),
    'life': re.compile(r'\b(?:CV|curriculum|resume|salary|visa|job (?:search|offer|interview|application)|my (?:wife|husband|partner|girlfriend|boyfriend|mother|father|mum|dad|sister|brother|kid|son|daughter|family|flat|house)|hospital|doctor|passport|birthday|home address|phone number|PhD student|supervisor|colleague)\b[^\n"]{0,40}', re.I),
    'affiliation': re.compile(r'\b(?:universit\w*|department|faculty|school of|institute|lab(?:oratory)?|campus)\b[^\n"]{0,40}', re.I),
}
CTX = {'username', 'words'}
tot = collections.Counter(); vals = collections.defaultdict(collections.Counter)
prompts = collections.Counter(); inb64 = 0
for f in sorted(glob.glob(root + '/**/*', recursive=True)):
    if not os.path.isfile(f) or not f.endswith(('.jsonl', '.json', '.md', '.tsv')):
        continue
    for line in open(f, errors='ignore'):
        for m in B64.finditer(line):
            inb64 += len(PAT['words'].findall(m.group(0))) if words else 0
        s = B64.sub(' ', line)
        for k, r in PAT.items():
            for m in r.finditer(s):
                tot[k] += 1
                v = s[max(0, m.start() - 40):m.end() + 40] if k in CTX else (m.group(1) if r.groups else m.group(0))
                vals[k][v.replace('\\n', ' ')[:120]] += 1
        if f.endswith('.jsonl') and '"type":"user"' in line:
            try:
                e = json.loads(line); c = e['message']['content']
            except Exception:
                continue
            if isinstance(c, str) and not e.get('isMeta'):
                prompts[c[:160].replace('\n', ' ')] += 1
for k in PAT:
    print(f'\n== {k}: {tot[k]} ({len(vals[k])} distinct)')
    for v, n in vals[k].most_common(40 if k not in CTX else 80):
        print(f'  {n:5d}  {v}')
print(f'\n== words inside base64 runs (left as they are): {inb64}')
print(f'\n== typed prompts: {sum(prompts.values())} ({len(prompts)} distinct)')
for v, n in prompts.most_common(200):
    print(f'  {n:5d}  {v}')
