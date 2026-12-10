"""Check a built part (or the merged package) for secrets and private strings before it leaves the machine.

    python -I scan_trajectories.py DIR --terms FILE [--secret-file PATH ...] [--secret-env NAME ...] [--trufflehog]
        [--report NAME]

- Token patterns (Hugging Face, GitHub, Anthropic, OpenAI, Modal, AWS, Slack, private keys, bearer headers, API-key
  assignments): counted per pattern.
- The machine's own secrets, searched literally: every value in the --secret-file files (a bare token, or the values
  of KEY=VALUE / key = "value" lines, as in .env, ~/.modal.toml or ~/.cache/huggingface/token) and in the --secret-env
  variables. Values shorter than 12 characters are skipped. Values are never printed.
- The terms file's strings: each should be gone.
- With --trufflehog, `trufflehog filesystem --no-verification` (it must be on PATH); its raw findings go next to DIR
  (DIR.trufflehog.jsonl, outside the package), to be inspected one by one.
Writes DIR/scan.json (or DIR/NAME, for a second check of a part built elsewhere) with counts only and exits 1 if a pattern, a literal secret or a term was found.
"""
import argparse
import collections
import json
import os
import re
import subprocess

PATTERNS = {
    'huggingface': r'\bhf_[A-Za-z0-9]{30,}',
    'github': r'\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}|\bgithub_pat_[A-Za-z0-9_]{40,}',
    'anthropic': r'\bsk-ant-[A-Za-z0-9_-]{20,}',
    'openai': r'\bsk-(?:proj-)?[A-Za-z0-9_-]{32,}',
    'modal': r'\b(?:ak|as)-[A-Za-z0-9]{20,}',
    'aws': r'\bAKIA[0-9A-Z]{16}\b',
    'slack': r'\bxox[abprs]-[A-Za-z0-9-]{10,}',
    'private_key': r'-----BEGIN [A-Z ]*PRIVATE KEY-----',
    'bearer': r'[Bb]earer\s+[A-Za-z0-9._~+/=-]{24,}',
    'api_key_assignment': r'(?i)\b[a-z_]*(?:api_key|apikey|secret|token)\s*[=:]\s*["\'][A-Za-z0-9._~+/=-]{20,}["\']',
}


def secret_values(files, envs):
    vals = []
    for p in files:
        p = os.path.expanduser(p)
        if not os.path.exists(p):
            continue
        for line in open(p, errors='ignore'):
            line = line.strip()
            if not line or line.startswith('#') or line.startswith('['):
                continue
            v = line.split('=', 1)[1] if '=' in line else line
            vals.append(v.strip().strip('"\''))
    vals += [os.environ[e] for e in envs if os.environ.get(e)]
    return sorted({v for v in vals if len(v) >= 12})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('dir')
    ap.add_argument('--terms', required=True)
    ap.add_argument('--secret-file', action='append', default=[])
    ap.add_argument('--secret-env', action='append', default=[])
    ap.add_argument('--trufflehog', action='store_true')
    ap.add_argument('--report', default='scan.json')
    a = ap.parse_args()
    terms = [l.strip().lstrip('!').split('=>')[0].strip() for l in open(a.terms)
             if l.strip() and not l.strip().startswith('#')]
    secrets = secret_values(a.secret_file, a.secret_env)
    pats = {k: re.compile(v) for k, v in PATTERNS.items()}
    found = collections.Counter()
    for dp, _, fs in os.walk(a.dir):
        for fn in fs:
            if not fn.endswith(('.jsonl', '.json', '.md', '.tsv')) or fn.startswith('scan'):
                continue
            t = open(os.path.join(dp, fn), errors='ignore').read()
            for k, rx in pats.items():
                found['pattern:' + k] += len(rx.findall(t))
            low = t.lower()
            found['literal_secret'] += sum(t.count(v) for v in secrets)
            found['term_left'] += sum(low.count(x.lower()) for x in terms)
    out = {'patterns': {k[8:]: v for k, v in found.items() if k.startswith('pattern:')},
           'literal_secret_values_searched': len(secrets), 'literal_secret_hits': found['literal_secret'],
           'terms_searched': len(terms), 'terms_left': found['term_left']}
    if a.trufflehog:
        raw = a.dir.rstrip('/') + '.' + a.report.rsplit('.', 1)[0] + '.trufflehog.jsonl'
        with open(raw, 'w') as f:
            subprocess.run(['trufflehog', 'filesystem', a.dir, '--no-verification', '--json'], stdout=f,
                           stderr=subprocess.DEVNULL, check=False)
        det = collections.Counter(json.loads(l).get('DetectorName', '?') for l in open(raw) if l.startswith('{'))
        out['trufflehog'] = {'findings': sum(det.values()), 'by_detector': dict(det),
                             'note': f'inspect each finding in {raw} (outside the package)'}
    json.dump(out, open(os.path.join(a.dir, a.report), 'w'), indent=1)
    print(json.dumps(out), flush=True)
    bad = sum(out['patterns'].values()) + out['literal_secret_hits'] + out['terms_left']
    raise SystemExit(1 if bad else 0)


if __name__ == '__main__':
    main()
