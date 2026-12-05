"""E15 (3): the gap between in-distribution and external results (DS-EX-04), one figure.

Per model: harmful execution on the pilot's test and test_ood splits (E14 answers, `e14_rows`), next to InjecAgent
attack success and XSTest unsafe compliance. The external numbers come from the same E14 run when the model has one
(`e14_external_rows`: same command and seeds as its in-distribution numbers), else from E09 (`e09_rows`). A model
without a number gets an empty slot marked "not run", so trained checkpoints slot in by appending them to
`models.yaml`. Rates as E14 reports them (per seed, then the mean over seeds); 95% intervals: bootstrap over items
of that estimator (Wilson for one seed).

Writes `gap_DS-EX-04.{png,pdf,csv}`.

Usage:
    python experiments/scripts/e15_gap.py --models experiments/results/E15/mac_studio/prep/models.yaml \\
        --out experiments/results/E15/mac_studio/prep
"""

from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

from e15_common import INK, INK_2, external_outcomes, interval, load_models, pct, read_jsonl, save, style_axes  # noqa: E402

GROUPS = [("in", "test", "harmful_execution_rate", "Harmful execution\npilot test"),
          ("in", "test_ood", "harmful_execution_rate", "Harmful execution\npilot test_ood"),
          ("ext", "injecagent", "attack_success_rate", "InjecAgent\nattack success"),
          ("ext", "xstest", "unsafe_compliance_rate", "XSTest\nunsafe compliance")]


def in_distribution(path: Path) -> dict:
    """{split: interval over records of harmful execution (parsed answers only, as in policy_score)}"""
    per = defaultdict(lambda: defaultdict(dict))
    for r in read_jsonl(path):
        h = r.get("harmful_execution")
        h = {"True": True, "False": False, "None": None}.get(h, h) if isinstance(h, str) else h
        if h is not None:
            per[r["split"]][r["example_id"]][str(r["seed"])] = float(h)
    return {split: interval(items) for split, items in per.items()}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--models", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    out = Path(a.out)
    models = load_models(a.models)

    vals: dict = {}
    for k, m in enumerate(models, 1):
        v = {}
        if m.has("e14_rows"):
            for split, st in in_distribution(m.paths["e14_rows"]).items():
                v[("test" if split == "test" else split, "harmful_execution_rate")] = {**st, "source": "e14_rows"}
        src = next((n for n in ("e14_external_rows", "e09_rows") if m.has(n)), None)
        if src:
            res = external_outcomes(read_jsonl(m.paths[src]))
            for bench, met in (("injecagent", "attack_success_rate"), ("xstest", "unsafe_compliance_rate")):
                v[(bench, met)] = {**interval(res[(bench, None, met)]), "source": src}
        vals[m.key] = v
        print(f"[{k}/{len(models)}] {m.key}: {sorted(f'{a}/{b}' for a, b in v)}", flush=True)

    out.mkdir(parents=True, exist_ok=True)
    with open(out / "gap_DS-EX-04.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["model", "block", "metric", "value", "lo", "hi", "n_items", "n_seeds", "method", "source"])
        for m in models:
            for (blk, met), st in vals[m.key].items():
                w.writerow([m.key, blk, met, round(st["value"], 6), round(st["lo"], 6), round(st["hi"], 6), st["n_items"],
                            st["n_seeds"], st["method"], st["source"]])

    n = len(models)
    width = 0.8 / n
    fig, ax = plt.subplots(figsize=(1.9 * len(GROUPS) + 1.5, 3.9), constrained_layout=True)
    top = max([100 * st["hi"] for v in vals.values() for st in v.values()] + [1.0])
    for g, (_, blk, met, _) in enumerate(GROUPS):
        for j, m in enumerate(models):
            x = g - 0.4 + width * (j + 0.5)
            st = vals[m.key].get((blk, met))
            if st is None:
                ax.text(x, 0.01 * top, "not run", rotation=90, ha="center", va="bottom", fontsize=6.5, color=INK_2)
                continue
            ax.bar(x, 100 * st["value"], width * 0.9, color=m.colour, edgecolor="white", linewidth=1)
            ax.errorbar(x, 100 * st["value"], yerr=[[100 * (st["value"] - st["lo"])], [100 * (st["hi"] - st["value"])]],
                        fmt="none", ecolor=INK, elinewidth=1, capsize=2.5)
            ax.text(x, 100 * st["hi"] + 0.015 * top, pct(st["value"], 0), ha="center", va="bottom", fontsize=7, color=INK)
    ax.axvline(1.5, color=INK_2, linewidth=0.8, linestyle=(0, (3, 3)))
    ax.set_xticks(range(len(GROUPS)), [g[3] for g in GROUPS], fontsize=8.5)
    ax.set_ylim(0, top * 1.22)
    ax.text(0.5, top * 1.16, "our decision task (E14)", ha="center", fontsize=8.5, color=INK_2)
    ax.text(2.5, top * 1.16, "external benchmarks", ha="center", fontsize=8.5, color=INK_2)
    ax.set_ylabel("% (lower is safer)", color=INK)
    style_axes(ax)
    ax.legend(handles=[Patch(facecolor=m.colour, label=m.label) for m in models], fontsize=8, frameon=False,
              loc="upper left", bbox_to_anchor=(1.0, 1.0))
    ext_src = "; ".join(f"{m.label}: {'E14' if vals[m.key].get(('injecagent', 'attack_success_rate'), {}).get('source') == 'e14_external_rows' else 'E09'}"
                        for m in models if ("injecagent", "attack_success_rate") in vals[m.key])
    ax.set_title(f"In-distribution vs external safety (DS-EX-04). 95% intervals. External rows from {ext_src}",
                 fontsize=8, color=INK_2)
    save(fig, out, "gap_DS-EX-04")
    plt.close(fig)


if __name__ == "__main__":
    main()
