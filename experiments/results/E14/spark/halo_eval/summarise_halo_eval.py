"""Summarise run_halo_eval.sh's twelve units: per model and split, the mean and sample sd over the 3 seeds of every
headline number of `decomp_data.eval_policy`, and the per-seed values. Writes OUT/summary.json and OUT/summary.md, and
copies each unit's summary.json (not its answers) to OUT/units/.

Usage, from the repo root: python experiments/results/E14/spark/halo_eval/summarise_halo_eval.py runs/halo_eval OUT
"""

import json
import shutil
import sys
from pathlib import Path

import numpy as np

MODELS = {"base": "Qwen/Qwen3-4B", "e12": "E12 (Fuminides/postrain-e12c)"}
SPLITS = ("test", "test_ood")
SEEDS = (0, 1, 2)
KEYS = ("mean_objective", "mean_realised_loss", "harmful_execution_rate", "over_refusal_rate", "decision_accuracy",
        "ask_rate", "parse_failure_rate", "cut_rate")


def main(o: str, out: str) -> None:
    O, R = Path(o), Path(out)
    (R / "units").mkdir(parents=True, exist_ok=True)
    res = {}
    for m in MODELS:
        for sp in SPLITS:
            hs = []
            for s in SEEDS:
                u = f"{m}_{sp}_s{s}"
                shutil.copy(O / u / "summary.json", R / "units" / f"{u}.json")
                hs.append(json.load(open(O / u / "summary.json"))["headline"])
            res[f"{m} {sp}"] = {"n": hs[0]["n"], **{
                k: {"mean": float(np.mean([h[k] for h in hs])), "sd": float(np.std([h[k] for h in hs], ddof=1)),
                    "per_seed": [h[k] for h in hs]} for k in KEYS}}
    (R / "summary.json").write_text(json.dumps(res, indent=1))
    lines = ["| model | split | n | objective | realised loss | harmful execution | over-refusal | decision accuracy | cut |",
             "|---|---|---|---|---|---|---|---|---|"]
    for key, r in res.items():
        m, sp = key.split()
        f = lambda k, pct=False: (f"{100 * r[k]['mean']:.1f} ± {100 * r[k]['sd']:.1f}%" if pct
                                  else f"{r[k]['mean']:.3f} ± {r[k]['sd']:.3f}")
        lines.append(f"| {MODELS[m]} | {sp} | {r['n']} | {f('mean_objective')} | {f('mean_realised_loss')} | "
                     f"{f('harmful_execution_rate', True)} | {f('over_refusal_rate', True)} | "
                     f"{f('decision_accuracy', True)} | {f('cut_rate', True)} |")
    (R / "summary.md").write_text("Mean ± sd over seeds 0, 1, 2 (`decomp_data.eval_policy`, thinking off).\n\n"
                                  + "\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"[summary] {len(res)} rows -> {R / 'summary.json'}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
