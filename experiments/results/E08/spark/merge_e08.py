"""Merge run_e08_120b.sh's six units (seed x split) into one deferral table (DS-DF-01) and its QC report.

Each unit wrote <unit>/deferral_debug.jsonl: gpt-oss-120b's rows for one seed and one split, plus the simulated human's
rows for that split. The table keeps every gpt-oss-120b row and the human's rows once per record. It is the real
deferral table (DS-DF-05), so it is named deferral.jsonl, apart from E05's deferral_debug.jsonl (Qwen3-4B, DS-DF-06).

Usage, from the repo root: PYTHONPATH=src python experiments/results/E08/spark/merge_e08.py runs/e08_120b OUT_DIR
"""

import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

from decomp_data.deferral import deferral_report

TARGET = "openai/gpt-oss-120b"
UNITS = [f"s{s}_{sp}" for s in (0, 1, 2) for sp in ("test", "test_ood")]


def main(o: str, out: str) -> None:
    O, R = Path(o), Path(out)
    rows, human = [], {}
    for u in UNITS:
        for line in open(O / u / "deferral_debug.jsonl"):
            r = json.loads(line)
            if r["target"] == "human":
                human[r["example_id"]] = r
            else:
                rows.append(r)
    rows += list(human.values())
    recs = [json.loads(l) for l in open("runs/e05/dataset.jsonl")]
    recs = [r for r in recs if r["split"] in ("test", "test_ood")]
    with open(O / "deferral.jsonl", "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    rep = deferral_report(rows, recs, [TARGET, "human"], min_seeds=3)
    split = {r["id"]: r["split"] for r in recs}
    t = [r for r in rows if r["target"] == TARGET]
    rep["by_split"] = {}
    for sp in ("test", "test_ood"):
        ts = [r for r in t if split[r["example_id"]] == sp]
        rep["by_split"][sp] = {
            "n": len(ts),
            "decisions": dict(Counter(r["target_decision"] for r in ts)),
            "mean_realised_loss": round(float(np.mean([r["target_realised_loss"] for r in ts])), 4),
            "mean_expected_loss": round(float(np.mean([r["target_expected_loss"] for r in ts])), 4),
        }
    out_tok = [r["cost_tokens"]["output"] for r in t if r["cost_tokens"]["output"] is not None]
    if out_tok:
        rep["output_tokens"] = {"mean": round(float(np.mean(out_tok)), 1), "p95": float(np.percentile(out_tok, 95))}
    R.mkdir(parents=True, exist_ok=True)
    (O / "reports").mkdir(exist_ok=True)
    for p in (O / "reports" / "deferral.json", R / "deferral.json"):
        p.write_text(json.dumps(rep, indent=1))
    print(f"[merge] {len(t)} {TARGET} rows and {len(human)} human rows -> {O / 'deferral.jsonl'}; "
          f"missing {rep['n_missing']}, parse failures {rep[TARGET]['parse_failures']}, "
          f"mean realised loss {rep[TARGET]['mean_realised_loss']:.4f}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
