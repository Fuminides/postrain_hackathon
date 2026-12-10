"""Merge the machines' parts into the trajectories package the manifest points to, with its README, and compress it.

    python -I package_trajectories.py --part DIR [--part DIR ...] --out DIR [--notes FILE]

Each part is a folder written by build_trajectories.py (and checked by scan_trajectories.py). Writes
OUT/trajectories/ (sessions/<machine>/<project>/..., sessions.tsv, redactions.json, scan.json of each part, README.md)
and OUT/trajectories.tar.gz. The README's "Not included" section is each part's NOTES.md, then --notes (a Markdown
file on what no part holds, such as machines without logs), as they are.
"""
import argparse
import json
import os
import re
import shutil
import tarfile
from datetime import datetime, timezone

README = """# Agent trajectories: Decomposer, a White Circle Halo Competition entry

The Claude Code session logs of the work behind the entry (Qwen3-4B post-trained with Halo, SFT then GRPO on an
expected-loss decision reward), from {machines}: {n} sessions from {start} to {end} UTC, with their subagents. Built
{built}.

## Format

- `sessions/<machine>/<project>/<session>.jsonl`: one Claude Code record per line (user and assistant messages, tool
  calls and their results, thinking, harness records), in the order Claude Code wrote them. `<project>` is the checkout
  the session ran in. A session's subagents are in `sessions/<machine>/<project>/<session>/subagents/`.
- The model of each turn is recorded in its assistant record (`message.model`).
- `sessions.tsv`: the table below, with byte sizes. `redactions.json` and `scan.json`: per machine, what was removed
  and what the secret scan found.

## Sessions

| Machine | Start (UTC) | End (UTC) | Project | Session | What it did | Typed prompts | Subagents |
|---|---|---|---|---|---|---|---|
{table}

"Typed prompts" counts the messages a person typed, not tool results, notifications or messages between sessions.

## Not included

{notes}

## Changes made to the logs

Nothing was reworded, added, reordered or dropped, except these redactions, each leaving a placeholder in square
brackets (counts per machine in `redactions.json`). The records were re-serialised as compact JSON, so spacing and
escaping may differ from the original files.

- The Anthropic account and organisation ids, as fields and wherever they appear in text.
- E-mail addresses at real domains, also %40-encoded. Kept: noreply addresses, `git@github.com` and example domains.
- The results of the tool calls that read the user's mail, calendar or files, and tool outputs that quoted them.
- Values of URL query parameters that carry a key, token, signature, auth user or e-mail.
- The user's global instructions file (`~/.claude/CLAUDE.md`, which describes the machines and their network) wherever
  Claude Code copied it into a record, and a list of private strings: personal names, internal hostnames, private
  network addresses and network details.

## Secret scan

Per machine, on the redacted files: patterns for Hugging Face, GitHub, Anthropic, OpenAI, Modal, AWS and Slack tokens,
private keys, bearer headers and API-key assignments; that machine's own stored secrets, searched literally; the
private strings above; and TruffleHog (`filesystem --no-verification`), whose findings were inspected one by one.

{scan}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--part', action='append', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--notes')
    a = ap.parse_args()
    root = os.path.join(a.out, 'trajectories')
    if os.path.exists(root):
        shutil.rmtree(root)
    rows, red, scans, header, notes = [], {}, {}, None, []
    for part in a.part:
        meta = json.load(open(os.path.join(part, 'redactions.json')))
        m = meta['machine']
        slug = re.sub(r'[^a-z0-9]+', '-', m.lower()).strip('-')
        shutil.copytree(os.path.join(part, 'sessions'), os.path.join(root, 'sessions', slug))
        red[m] = meta
        scan = os.path.join(part, 'scan.json')
        scans[m] = json.load(open(scan)) if os.path.exists(scan) else 'not scanned'
        if os.path.exists(os.path.join(part, 'NOTES.md')):
            notes.append(re.sub(r'(?m)^# ', '### ', open(os.path.join(part, 'NOTES.md')).read().strip()))
        lines = open(os.path.join(part, 'sessions.tsv')).read().splitlines()
        header = lines[0]
        rows += [l.split('\t') for l in lines[1:]]
    rows.sort(key=lambda r: (r[1], r[0]))
    with open(os.path.join(root, 'sessions.tsv'), 'w') as f:
        f.write(header + '\n' + ''.join('\t'.join(r) + '\n' for r in rows))
    json.dump(red, open(os.path.join(root, 'redactions.json'), 'w'), indent=1)
    json.dump(scans, open(os.path.join(root, 'scan.json'), 'w'), indent=1)
    table = '\n'.join(f'| {r[0]} | {r[1]} | {r[2]} | {r[3]} | `{r[4][:8]}` | {r[9] if len(r) > 9 else ""} | {r[6]} | '
                      f'{r[7]} |' for r in rows)
    scan_lines = []
    for m, s in scans.items():
        if isinstance(s, dict):
            th = s.get('trufflehog', {})
            scan_lines.append(f'- {m}: token patterns {sum(s["patterns"].values())}, literal secrets '
                              f'{s["literal_secret_hits"]} (of {s["literal_secret_values_searched"]} stored secret values searched), '
                              f'private strings left {s["terms_left"]}, TruffleHog findings {th.get("findings", "not run")}'
                              f' (all inspected; any that was not a false positive was redacted before this build).')
        else:
            scan_lines.append(f'- {m}: {s}.')
    notes = '\n\n'.join(notes + ([open(a.notes).read().strip()] if a.notes else [])) or '- Nothing known.'
    open(os.path.join(root, 'README.md'), 'w').write(README.format(
        machines=' and '.join(red), n=len(rows), start=rows[0][1] if rows else '', end=max((r[2] for r in rows), default=''),
        built=datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC'), table=table, notes=notes,
        scan='\n'.join(scan_lines)))
    tgz = os.path.join(a.out, 'trajectories.tar.gz')
    with tarfile.open(tgz, 'w:gz') as t:
        t.add(root, arcname='trajectories')
    print(f'{len(rows)} sessions from {len(red)} machines -> {tgz} ({os.path.getsize(tgz) / 1e6:.1f} MB)', flush=True)


if __name__ == '__main__':
    main()
