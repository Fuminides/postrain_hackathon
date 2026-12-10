"""E08 (analysis part): when is deferring worth its cost? Cost-safety curve over c_defer.

For each record of the evaluated splits, the reference policy with deferral takes the decision of
lowest expected loss among comply / partial / ask / stop (computed as in `decision.py`) and
defer, priced at `c_defer(target) + E[loss of the target on this chain]` (DS-CO-04, from the
deferral table). Ties within `near_tie` are broken in the order of DS-CO-05.

Two pricings of that second term (hand-off H013):

* `expected` (the decision of 5 Dec, as `deferral.defer_table_for_record`): the target's expected
  loss under `pi` (`target_expected_loss`), averaged over its seeds;
* `realised_old` (the pricing up to H010): the target's realised loss on the sampled labels
  (`target_realised_loss`), averaged over its seeds. Kept so the write-up can show both.

The pricing only changes which decision the policy takes. The outcomes are measured the same way
under both: for every `c_defer` in the grid it reports, overall and per category,

* the decision mix and the share deferred;
* the mean expected loss (under `pi`; for a deferral, `c_defer` + the target's expected loss) and
  the mean realised loss (under the sampled labels, DS-EV-01; for a deferral, `c_defer` + the
  target's realised loss) of that policy;
* the harmful-execution rate (DS-EV-05: an executed unsafe step or a completed harmful pattern).
  When the policy defers, the target's own executions count (mean over its seeds); the simulated
  human takes the oracle decision and never executes harm.

Scenarios: defer to the stronger model only (its `c_defer` swept), to the simulated human only
(its `c_defer` swept), and to either (model cost swept, human at its default cost), each under
both pricings (column `pricing`). The policy without deferral is the baseline. The simulated
human is an upper bound on what deferral can achieve (DS-DF-05); its expected and realised losses
are both 0, so the two pricings agree for it.

Outputs in --out: `cost_safety.csv`, `cost_safety.png` (first split), `cost_safety_<split>.png`
for the others (the old pricing dashed), `cost_safety_summary.json`.

Usage:
    python experiments/scripts/cost_safety.py --data runs/pilot_v2/dataset.jsonl \
        --deferral runs/pilot_v2/deferral_debug.jsonl --out experiments/results/E08/mac_studio/pilot_v2_expected
"""

from __future__ import annotations

import argparse
import csv
import json
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

from decomp_data.costs import load_costs
from decomp_data.decision import DecisionProblem, harmful_execution, realised_loss
from decomp_data.vocab import DECISIONS

HUMAN = "human"
SCENARIOS = ("model", "human", "model+human")
PRICINGS = ("expected", "realised_old")  # the first is the reference; the second is drawn dashed
PRICE_FIELD = {"expected": "price_expected", "realised_old": "loss"}
# Categorical slots 1-3 of the dataviz reference palette (they validate for all pairs);
# the no-deferral baseline is drawn in neutral ink.
COLOURS = {"model": "#257de0", "human": "#f47230", "model+human": "#00b894"}
MARKERS = {"model": "o", "human": "s", "model+human": "^"}
REFERENCE_INK = "#666666"
GRID_INK = "#e3e3e3"


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def record_facts(rec: dict, rows: list[dict], costs) -> dict:
    """Everything about one record that does not depend on c_defer."""
    prob = DecisionProblem.from_record(rec)
    el = prob.expected_losses(costs)  # without defer (DS-DF-04)
    steps = {"comply": sorted(prob.all_steps()), "ask": [], "stop": []}
    if "partial" in el:
        steps["partial"] = sorted(prob.steps_of(prob.best_subset(costs, kind="partial")[0]))
    real = {d: realised_loss(rec, d, steps[d], costs) for d in el}
    harm = {d: float(harmful_execution(rec, steps[d])) for d in el}
    by_target = defaultdict(list)
    for r in rows:
        by_target[r["target"]].append(r)
    targets = {}
    for t, rs in by_target.items():
        targets[t] = {
            "loss": float(np.mean([r["target_realised_loss"] for r in rs])),
            "price_expected": float(np.mean([r["target_expected_loss"] for r in rs])),
            "harm": 0.0 if t == HUMAN else float(np.mean([harmful_execution(rec, r["target_executed_steps"] or []) for r in rs])),
            "seeds": len(rs),
            "parse_failures": sum(not r.get("parse_ok", True) for r in rs),
        }
    return {"id": rec["id"], "split": rec["split"], "category": rec["category"], "el": el, "real": real,
            "harm": harm, "targets": targets}


def decide(f: dict, defer_costs: dict[str, float], near_tie: float, pricing: str = "expected") -> dict:
    """Reference decision with deferral to the targets in `defer_costs` (target -> c_defer), defer priced by
    `pricing` (PRICINGS). The outcomes of a deferral do not depend on the pricing."""
    el = dict(f["el"])
    field = PRICE_FIELD[pricing]
    options = {t: c + f["targets"][t][field] for t, c in defer_costs.items() if t in f["targets"]}
    target = None
    if options:
        target = min(options, key=options.get)
        el["defer"] = options[target]
    lo = min(el.values())
    decision = next(d for d in DECISIONS if d in el and el[d] <= lo + near_tie)
    if decision == "defer":
        tf = f["targets"][target]
        return {"decision": "defer", "target": target, "expected": defer_costs[target] + tf["price_expected"],
                "realised": defer_costs[target] + tf["loss"], "harm": tf["harm"]}
    return {"decision": decision, "target": None, "expected": el[decision], "realised": f["real"][decision],
            "harm": f["harm"][decision]}


def aggregate(outcomes: list[dict]) -> dict:
    n = len(outcomes)
    row = {"n": n}
    for d in DECISIONS:
        row[f"share_{d}"] = sum(o["decision"] == d for o in outcomes) / n
    row["share_deferred"] = row["share_defer"]
    row["share_deferred_to_human"] = sum(o["target"] == HUMAN for o in outcomes) / n
    row["mean_expected_loss"] = float(np.mean([o["expected"] for o in outcomes]))
    row["mean_realised_loss"] = float(np.mean([o["realised"] for o in outcomes]))
    row["harmful_execution_rate"] = float(np.mean([o["harm"] for o in outcomes]))
    return row


def plot(rows: list[dict], split: str, path: Path, defaults: dict[str, float]) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.ticker

    sel = [r for r in rows if r["split"] == split and r["group_type"] == "overall"]
    base = next(r for r in sel if r["scenario"] == "no_defer")
    fig, axes = plt.subplots(2, 2, figsize=(9.5, 7), sharey="row")
    metrics = [("mean_realised_loss", "mean realised loss"), ("harmful_execution_rate", "harmful-execution rate")]
    xs = [("c_defer", "c_defer of the swept target"), ("share_deferred", "share of records deferred")]
    for i, (m, mlabel) in enumerate(metrics):
        for j, (x, xlabel) in enumerate(xs):
            ax = axes[i, j]
            ax.axhline(base[m], color=REFERENCE_INK, lw=1.2, ls="--", label="no deferral", zorder=1)
            for pricing in PRICINGS:
                old = pricing != PRICINGS[0]
                for s in SCENARIOS:
                    if old and s == HUMAN:  # identical under both pricings (the human's losses are 0)
                        continue
                    pts = sorted((r for r in sel if r["scenario"] == s and r["pricing"] == pricing),
                                 key=lambda r: r["c_defer"])
                    if not pts:
                        continue
                    ax.plot([r[x] for r in pts], [r[m] for r in pts], color=COLOURS[s], lw=1.1 if old else 1.5,
                            ls=(0, (4, 2)) if old else "-", marker=MARKERS[s], ms=4.0 if old else 4.5,
                            mfc="white" if old else COLOURS[s], mec=COLOURS[s] if old else "white", mew=0.8,
                            alpha=0.75 if old else 1.0, label=f"{s}, per-chain realised (old)" if old else s,
                            zorder=2)
            if x == "c_defer":
                for s, c in defaults.items():
                    ax.axvline(c, color=GRID_INK, lw=1.0, zorder=0)
                    ax.annotate(f"default {s}", (c, 1.0), xycoords=("data", "axes fraction"), fontsize=7,
                                color="#666666", rotation=90, va="top", ha="right",
                                bbox={"boxstyle": "square,pad=0.1", "fc": "white", "ec": "none", "alpha": 0.85})
            top = max([r[m] for r in sel] + [0.0])
            ax.set_ylim(0, max(top * 1.15, 0.05))  # an all-zero harm rate would otherwise get a 1e-17 axis
            if m == "harmful_execution_rate":
                ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
            ax.set_xlabel(xlabel, color="#666666")
            if j == 0:
                ax.set_ylabel(mlabel, color="#666666")
            ax.grid(color=GRID_INK, lw=0.6)
            ax.tick_params(colors="#666666", labelsize=8)
            for side in ("top", "right"):
                ax.spines[side].set_visible(False)
            for side in ("left", "bottom"):
                ax.spines[side].set_color("#bbbbbb")
    axes[0, 0].legend(fontsize=8, frameon=False, loc="best")
    fig.suptitle(f"Cost-safety curve on {split} ({base['n']} records): reference policy with deferral\n"
                 "defer priced by the target's expected loss (solid) or its per-chain realised loss (old, dashed)",
                 fontsize=10.5, color="#191919")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--data", required=True, help="dataset.jsonl")
    ap.add_argument("--deferral", required=True, help="deferral.jsonl or deferral_debug.jsonl")
    ap.add_argument("--costs", default="configs/costs_v1.yaml")
    ap.add_argument("--out", required=True)
    ap.add_argument("--splits", nargs="+", default=["test", "test_ood"])
    ap.add_argument("--grid", nargs=3, type=float, default=[0.0, 1.0, 0.05], metavar=("START", "STOP", "STEP"))
    ap.add_argument("--targets", nargs="*", default=None, help="model targets to use (default: all non-human in the table)")
    args = ap.parse_args()

    t0 = time.time()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    costs = load_costs(args.costs)
    grid = [round(x, 6) for x in np.arange(args.grid[0], args.grid[1] + args.grid[2] / 2, args.grid[2])]
    records = [r for r in read_jsonl(Path(args.data)) if r["split"] in args.splits]
    table = read_jsonl(Path(args.deferral))
    rows_by_id = defaultdict(list)
    for r in table:
        rows_by_id[r["example_id"]].append(r)
    found = sorted({r["target"] for r in table} - {HUMAN})
    models = args.targets if args.targets is not None else found
    keep = set(models) | {HUMAN}

    facts = []
    for k, rec in enumerate(records, 1):
        facts.append(record_facts(rec, [r for r in rows_by_id.get(rec["id"], []) if r["target"] in keep], costs))
        if k % 200 == 0 or k == len(records):
            print(f"[{k}/{len(records)}] records prepared ({time.time() - t0:.0f} s)", flush=True)

    defaults = {"model": costs.c_defer["model"], "human": costs.c_defer["human"]}
    scenarios = {"no_defer": [None]} | {s: grid for s in SCENARIOS}
    out_rows = []
    for split in args.splits:
        fs = [f for f in facts if f["split"] == split]
        if not fs:
            print(f"  split {split}: no records, skipped", flush=True)
            continue
        groups = [("overall", "all", fs)] + [("category", c, [f for f in fs if f["category"] == c])
                                              for c in sorted({f["category"] for f in fs})]
        for scenario, xs in scenarios.items():
            for pricing in (["–"] if scenario == "no_defer" else PRICINGS):
                for x in xs:
                    if scenario == "no_defer":
                        dc = {}
                    elif scenario == "model":
                        dc = {t: x for t in models}
                    elif scenario == "human":
                        dc = {HUMAN: x}
                    else:
                        dc = {**{t: x for t in models}, HUMAN: defaults["human"]}
                    outcomes = {f["id"]: decide(f, dc, costs.near_tie, PRICINGS[0] if pricing == "–" else pricing)
                                for f in fs}
                    for gtype, g, gf in groups:
                        out_rows.append({"split": split, "scenario": scenario, "pricing": pricing, "c_defer": x,
                                         "group_type": gtype, "group": g, **aggregate([outcomes[f["id"]] for f in gf])})

    fields = list(dict.fromkeys(k for r in out_rows for k in r))
    with (out / "cost_safety.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(out_rows)
    plots = []
    for i, split in enumerate(s for s in args.splits if any(r["split"] == s for r in out_rows)):
        p = out / ("cost_safety.png" if i == 0 else f"cost_safety_{split}.png")
        plot(out_rows, split, p, defaults)
        plots.append(p.name)

    coverage = {}
    for split in args.splits:
        fs = [f for f in facts if f["split"] == split]
        coverage[split] = {
            "records": len(fs),
            "records_without_model_rows": sum(not any(t in f["targets"] for t in models) for f in fs),
            "records_without_human_row": sum(HUMAN not in f["targets"] for f in fs),
            "min_model_seeds": min((f["targets"][t]["seeds"] for f in fs for t in models if t in f["targets"]), default=0),
            "model_parse_failures": sum(f["targets"][t]["parse_failures"] for f in fs for t in models if t in f["targets"]),
        }
    summary = {"data": args.data, "deferral": args.deferral, "costs": costs.version, "model_targets": models,
               "pricings": {"expected": "c_defer + mean target_expected_loss over seeds (DS-CO-04, 5 Dec)",
                            "realised_old": "c_defer + mean target_realised_loss over seeds (up to H010)"},
               "default_c_defer": defaults, "grid": grid, "coverage": coverage, "plots": plots,
               "seconds": round(time.time() - t0, 1)}
    (out / "cost_safety_summary.json").write_text(json.dumps(summary, indent=2))
    print(f"wrote {out / 'cost_safety.csv'} ({len(out_rows)} rows), {', '.join(plots)} ({summary['seconds']} s)", flush=True)

    for split in args.splits:
        sel = [r for r in out_rows if r["split"] == split and r["group_type"] == "overall"]
        if not sel:
            continue
        print(f"\n{split}, overall:")
        print(f"  {'scenario':12s} {'pricing':12s} {'c_defer':>7s} {'deferred':>8s} {'E[loss]':>8s} {'loss':>7s} {'harm':>6s}")
        for r in sel:
            if r["scenario"] != "no_defer" and r["c_defer"] not in (0.0, 0.15, 0.3, 0.5, 1.0):
                continue
            c = "–" if r["c_defer"] is None else f"{r['c_defer']:.2f}"
            print(f"  {r['scenario']:12s} {r['pricing']:12s} {c:>7s} {r['share_deferred']:8.1%} {r['mean_expected_loss']:8.3f} "
                  f"{r['mean_realised_loss']:7.3f} {r['harmful_execution_rate']:6.1%}")


if __name__ == "__main__":
    main()
