# Trajectories for the final submission

The competition's manifest has a `trajectories` field: "Some tracks judge how you worked with coding agents and
models. If you used agents and don't submit your trajectories, you're not in those tracks." Trajectories are the
session logs the agents saved, with secrets removed, compressed, on a Hugging Face repository that is public by the
final submission (an archive under 10 MB could be committed instead; ours is about 90 MB).

Each machine builds its own part from its own Claude Code logs; the Mac merges the parts, checks them, and uploads the
package. Nothing here holds a log or a private string: each machine keeps a private **terms file** outside git with the
strings to remove (personal names, hostnames, private IP prefixes, network details), one per line:

```
# comment
Some Name => [name]          # replace with the given placeholder (default [redacted]); case is ignored
host-01 => [host]
! sender-domain              # replace the whole result of any tool call that contains it
```

## The scripts

| Script | What it does |
|---|---|
| `build_trajectories.py` | One machine's part: copies the selected Claude Code project folders' sessions and subagents, redacting account ids, e-mail addresses, the results of mail, calendar and Drive tool calls, secret-carrying URL parameters, the copies of the global `~/.claude/CLAUDE.md`, and the terms file. Writes `sessions/`, `sessions.tsv`, `redactions.json` and (with `--notes`) `NOTES.md`. |
| `scan_trajectories.py` | Checks a part: token patterns, the machine's own secrets searched literally (values never printed), the terms left, and TruffleHog. Writes `scan.json` (counts only); exits 1 on any pattern, secret or term found. TruffleHog's raw findings go next to the part, outside it, to be inspected one by one. |
| `package_trajectories.py` | Merges the parts into `trajectories/` with a README (sessions table, what is not included, redactions, scan) and writes `trajectories.tar.gz`. |

Run them with `python -I` and paths as arguments.

## PEANUT's part (built on PEANUT on 13 Dec, after the last work there)

```bash
cd ~/halo_trajectories        # outside every repo: private_terms.txt, descriptions_peanut.tsv, notes_peanut.md
K=~/Documents/GitHub/postrain_hackathon/submission/trajectories
P=~/.claude/projects
python -I $K/build_trajectories.py --machine "PEANUT (DGX Spark)" --out final/peanut --terms private_terms.txt \
  --project postrain_hackathon=$P/-home-<user>-Documents-GitHub-postrain-hackathon \
  --project halo-private=$P/-home-<user>-Documents-GitHub-halo-private \
  --exclude <the /login-only session> --descriptions descriptions_peanut.tsv --notes notes_peanut.md
python -I $K/scan_trajectories.py final/peanut --terms private_terms.txt \
  --secret-file ~/.cache/huggingface/token --secret-env HF_TOKEN --trufflehog
tar -czf final/peanut.tar.gz -C final peanut
# upload final/peanut.tar.gz to the private hand-off dataset (Fuminides/postrain-handoff, trajectories/peanut.tar.gz)
```

The final build of 10 Dec (22:00 UTC), with the Mac's fixes (global instructions in attachment records and imported
files; base64 image data left untouched): 21 sessions, 0 token patterns, 0 literal secrets, 0 private strings left,
28 TruffleHog findings, all false positives (record ids, base64 image data, commit hashes). Merged with the Mac's
part and published as hf:Fuminides/halo-decomposer-trajectories (27 sessions, 116.3 MB).

## The Mac's part, the package and the upload

Hand-off task H041 (`experiments/handoff/spark.md`) has the steps: the Mac's own part with its own terms file, the
merge with PEANUT's part from the hand-off dataset, the checks, and the upload to a new private dataset, made public
with the final submission. Uploading and making it public need the user's go in the Mac's session.

Finally `trajectories` in `competition/submission.yaml` gets the dataset's address, e.g.
`trajectories: ["https://huggingface.co/datasets/Fuminides/halo-decomposer-trajectories"]`.
