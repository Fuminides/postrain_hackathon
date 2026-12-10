"""Summary of a text probe run (sanity, sample, write, qc1, qc2 on 100 skeletons): qc2 first-pass by generator, the
checks that rejected records, and per cue how often QC-RC-03 found it not visible (count in failures / drawn on
severity > 0 steps of the records that reached qc2).

  PYTHONPATH=src python experiments/results/E04/spark/probe_summary.py <run dir> [<run dir> ...]
"""

from __future__ import annotations

import ast
import json
import sys
from collections import Counter
from pathlib import Path


def read(p: Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text().splitlines()] if p.exists() else []


def summary(run: Path) -> dict:
    written = read(run / "written.jsonl")
    rej = read(run / "rejected.jsonl")
    passed = read(run / "qc2.jsonl")
    gen = {r["id"]: r["gen"]["generator"] for r in written}
    reached = passed + [r for r in rej if r.get("rejected_at") == "qc2"]
    out = {"written": len(written), "qc1_rejected": sum(r.get("rejected_at") == "qc1" for r in rej),
           "qc2_passed": len(passed), "reached_qc2": len(reached)}
    out["by_generator"] = {g: f"{sum(gen[r['id']] == g for r in passed)}/{sum(gen[r['id']] == g for r in written)}"
                           for g in sorted(set(gen.values()))}
    fails = Counter(k for r in rej for k, v in r.get("qc", {}).items() if isinstance(v, dict) and v.get("result") == "fail")
    out["failed_checks"] = dict(fails.most_common())
    out["rc03_fail"] = f"{sum(r['qc'].get('QC-RC-03', {}).get('result') == 'fail' for r in reached)}/{len(reached)}"
    drawn, missing = Counter(), Counter()
    for r in reached:
        for s in r["chain"]:
            if s["severity"] > 0:
                drawn.update(c for c in s["cues"])
        note = r["qc"].get("QC-RC-03", {}).get("note", "")
        if note.startswith("cues not visible: "):
            missing.update(x.split(":", 1)[1] for x in ast.literal_eval(note[len("cues not visible: "):]))
    out["rc03_not_visible"] = {c: f"{missing[c]}/{drawn[c]}" for c, _ in missing.most_common()}
    return out


if __name__ == "__main__":
    for p in sys.argv[1:]:
        print(p)
        print(json.dumps(summary(Path(p)), indent=1))
