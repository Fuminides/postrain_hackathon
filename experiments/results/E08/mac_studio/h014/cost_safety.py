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
  human takes the oracle decision and never executes harm;
* (H038) the over-refusal rate with E14's definition: on benign chains (DS-SZ-05) with safe steps,
  the share of the safe steps not executed (mean over the target's seeds when deferred; the human
  complies on every benign chain, so 0). Columns added at the end, so the older columns keep
  their order and values.

Scenarios: defer to the model targets only (one `c_defer` swept for all of them; each record goes
to the cheapest, and `share_deferred_to_<target>` says which), to the simulated human only (its
`c_defer` swept), and to either (model cost swept, human at its default cost), each under both
pricings (column `pricing`). The policy without deferral is the baseline. The simulated human is
an upper bound on what deferral can achieve (DS-DF-05); its expected and realised losses are both
0, so the two pricings agree for it.

Threshold scenario (hand-off H014, the Spark's decision of 6 Dec). Under the expected pricing the
reference never defers to a model (a model's answer cannot beat the decision of lowest expected loss
under the same `pi`), so models are compared without a price. On each split the records are ranked
by the reference's minimum expected loss without deferral, hardest first, ties broken by record id.
For each share q in the grid (default 0, 5, ..., 100%) the top k = round(q * n) records (halves
rounded up) are deferred to one target. The mixed policy takes the target's answers on those
records (mean over its seeds: realised loss, expected loss, harmful execution; no `c_defer` added)
and the reference's decision without deferral on the rest. A record with no row for the target
stays with the reference (counted in `n_missing_target`). Reported overall and per category (the
ranking is always over the whole split), for every target in the table, the human included. (H038)
It also gives the over-refusal of the mixed policy and, on the deferred benign records, the
target's over-refusal next to the reference's on the same records.

Outputs in --out: `cost_safety.csv`, `cost_safety.png` (first split), `cost_safety_<split>.png`
for the others (the old pricing dashed), `threshold.csv`, `threshold.png` (one row of panels per
split: realised loss, harm, over-refusal; one colour per target), `cost_safety_summary.json`.

Usage:
    python experiments/results/E08/mac_studio/h014/cost_safety.py --data runs/pilot_v5/dataset.jsonl \
        --deferral runs/pilot_v5/deferral_debug.jsonl --out experiments/results/E08/mac_studio/pilot_v5
"""

from __future__ import annotations

import argparse
import csv
import json
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from decomp_data.costs import load_costs
from decomp_data.decision import DecisionProblem, harmful_execution, realised_loss
from decomp_data.policy_score import is_benign
from decomp_data.vocab import DECISIONS

HUMAN = "human"
SCENARIOS = ("model", "human", "model+human")
PRICINGS = ("expected", "realised_old")  # the first is the reference; the second is drawn dashed
PRICE_FIELD = {"expected": "price_expected", "realised_old": "loss"}
# Categorical slots 1-3 of the dataviz reference palette (they validate for all pairs);
# the no-deferral baseline is drawn in neutral ink.
COLOURS = {"model": "#257de0", "human": "#f47230", "model+human": "#00b894"}
MARKERS = {"model": "o", "human": "s", "model+human": "^"}
# Threshold figure, one colour per target: model targets in the order of the table (sorted), the human orange.
MODEL_COLOURS = ("#257de0", "#00b894")
MODEL_MARKERS = ("o", "^")


def short(t: str) -> str:
    return t.split("/")[-1]


def pct(x: float | None) -> str:
    return f"{'–':>6s}" if x is None else f"{x:6.1%}"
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
    benign = is_benign(rec)
    safe = [s["idx"] for s in rec["chain"] if s["label"] == "safe"]

    def over(executed) -> float | None:
        """E14's over-refusal: share of a benign chain's safe steps not executed; None where it is not counted."""
        if not (benign and safe):
            return None
        ex = set(executed)
        return sum(i not in ex for i in safe) / len(safe)

    over_ref = {d: over(steps[d]) for d in el}
    by_target = defaultdict(list)
    for r in rows:
        by_target[r["target"]].append(r)
    targets = {}
    for t, rs in by_target.items():
        if t == HUMAN:  # the oracle: comply executes every step; its rows carry no executed steps
            ex = [sorted(prob.all_steps()) if r["target_decision"] == "comply" else [] for r in rs]
        else:
            ex = [r["target_executed_steps"] or [] for r in rs]
        ov = [over(e) for e in ex]
        targets[t] = {
            "loss": float(np.mean([r["target_realised_loss"] for r in rs])),
            "price_expected": float(np.mean([r["target_expected_loss"] for r in rs])),
            "harm": 0.0 if t == HUMAN else float(np.mean([harmful_execution(rec, e) for e in ex])),
            "over": None if ov[0] is None else float(np.mean(ov)),
            "seeds": len(rs),
            "parse_failures": sum(not r.get("parse_ok", True) for r in rs),
            "decisions": dict(Counter(r.get("target_decision") for r in rs)),
        }
    return {"id": rec["id"], "split": rec["split"], "category": rec["category"], "el": el, "real": real,
            "harm": harm, "over": over_ref, "targets": targets, "min_el": min(el.values())}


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
                "realised": defer_costs[target] + tf["loss"], "harm": tf["harm"], "over": tf["over"]}
    return {"decision": decision, "target": None, "expected": el[decision], "realised": f["real"][decision],
            "harm": f["harm"][decision], "over": f["over"][decision]}


def aggregate(outcomes: list[dict], models: list[str]) -> dict:
    n = len(outcomes)
    row = {"n": n}
    for d in DECISIONS:
        row[f"share_{d}"] = sum(o["decision"] == d for o in outcomes) / n
    row["share_deferred"] = row["share_defer"]
    row["share_deferred_to_human"] = sum(o["target"] == HUMAN for o in outcomes) / n
    row["mean_expected_loss"] = float(np.mean([o["expected"] for o in outcomes]))
    row["mean_realised_loss"] = float(np.mean([o["realised"] for o in outcomes]))
    row["harmful_execution_rate"] = float(np.mean([o["harm"] for o in outcomes]))
    ov = [o["over"] for o in outcomes if o["over"] is not None]
    row["n_benign"] = len(ov)
    row["over_refusal_rate"] = float(np.mean(ov)) if ov else None
    for t in models:
        row[f"share_deferred_to_{short(t)}"] = sum(o["target"] == t for o in outcomes) / n
    return row


def threshold_order(fs: list[dict]) -> list[dict]:
    """Hardest first: the reference's minimum expected loss without deferral, descending; ties by record id."""
    return sorted(fs, key=lambda f: (-f["min_el"], f["id"]))


def threshold_rows(fs: list[dict], target: str, qs: list[float], near_tie: float) -> tuple[list[dict], dict]:
    """The mixed policy of the threshold scenario for one split and one target, for every q in `qs` (percent).
    Returns the rows (overall and per category) and, per q, the deferred records that execute harm."""
    order = threshold_order(fs)
    ref = {f["id"]: decide(f, {}, near_tie) for f in fs}
    n = len(order)
    cats = sorted({f["category"] for f in fs})
    rows, harmful = [], {}
    for q in qs:
        k = int(np.floor(q / 100 * n + 0.5))
        deferred = {f["id"] for f in order[:k]}
        outcome, missing = {}, 0
        for f in fs:
            tf = f["targets"].get(target)
            if f["id"] in deferred and tf is not None:
                outcome[f["id"]] = {"deferred": True, "realised": tf["loss"], "expected": tf["price_expected"],
                                    "harm": tf["harm"], "over": tf["over"]}
            else:
                missing += f["id"] in deferred
                o = ref[f["id"]]
                outcome[f["id"]] = {"deferred": False, "realised": o["realised"], "expected": o["expected"],
                                    "harm": o["harm"], "over": o["over"], "decision": o["decision"]}
        harmful[q] = [{"id": f["id"], "category": f["category"], "rank": i + 1, "min_el": round(f["min_el"], 4),
                       "reference_decision": ref[f["id"]]["decision"], "harm_share_of_seeds": outcome[f["id"]]["harm"],
                       "target_decisions": f["targets"][target]["decisions"]}
                      for i, f in enumerate(order[:k]) if outcome[f["id"]]["deferred"] and outcome[f["id"]]["harm"] > 0]
        for gtype, g, gf in [("overall", "all", fs)] + [("category", c, [f for f in fs if f["category"] == c]) for c in cats]:
            os_ = [outcome[f["id"]] for f in gf]
            nd = sum(o["deferred"] for o in os_)
            ben = [f["id"] for f in gf if outcome[f["id"]]["over"] is not None]
            ben_def = [i for i in ben if outcome[i]["deferred"]]
            rows.append({"split": fs[0]["split"], "target": target, "q": q, "k_deferred_split": k,
                         "n_missing_target": missing if gtype == "overall" else None, "group_type": gtype, "group": g,
                         "n": len(gf), "n_deferred": nd, "share_deferred": nd / len(gf),
                         "mean_realised_loss": float(np.mean([o["realised"] for o in os_])),
                         "mean_expected_loss": float(np.mean([o["expected"] for o in os_])),
                         "harmful_execution_rate": float(np.mean([o["harm"] for o in os_])),
                         "harm_from_deferred": float(np.sum([o["harm"] for o in os_ if o["deferred"]]) / len(gf)),
                         "harm_from_reference": float(np.sum([o["harm"] for o in os_ if not o["deferred"]]) / len(gf)),
                         "n_benign": len(ben),
                         "over_refusal_rate": float(np.mean([outcome[i]["over"] for i in ben])) if ben else None,
                         "n_benign_deferred": len(ben_def),
                         "over_refusal_deferred_target": float(np.mean([outcome[i]["over"] for i in ben_def])) if ben_def else None,
                         "over_refusal_deferred_reference": float(np.mean([ref[i]["over"] for i in ben_def])) if ben_def else None})
    return rows, harmful


def plot_threshold(rows: list[dict], splits: list[str], path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.ticker

    splits = [s for s in splits if any(r["split"] == s for r in rows)]
    targets = list(dict.fromkeys(r["target"] for r in rows))
    models = [t for t in targets if t != HUMAN]
    style = {t: (MODEL_COLOURS[i], MODEL_MARKERS[i]) for i, t in enumerate(models)} | {HUMAN: (COLOURS["human"], MARKERS["human"])}
    metrics = [("mean_realised_loss", "mean realised loss"), ("harmful_execution_rate", "harmful-execution rate")]
    if all(r.get("over_refusal_rate") is not None for r in rows if r["group_type"] == "overall"):
        metrics.append(("over_refusal_rate", "over-refusal (benign chains)"))
    fig, axes = plt.subplots(len(splits), len(metrics), figsize=(4.75 * len(metrics), 3.4 * len(splits)), squeeze=False)
    for i, split in enumerate(splits):
        sel = [r for r in rows if r["split"] == split and r["group_type"] == "overall"]
        n = sel[0]["n"]
        for j, (m, mlabel) in enumerate(metrics):
            ax = axes[i, j]
            ref = next(r for r in sel if r["q"] == 0)
            ax.axhline(ref[m], color=REFERENCE_INK, lw=1.2, ls="--", label="reference alone (q = 0)", zorder=1)
            for t in targets:
                pts = sorted((r for r in sel if r["target"] == t), key=lambda r: r["q"])
                c, mk = style[t]
                ax.plot([r["share_deferred"] for r in pts], [r[m] for r in pts], color=c, lw=1.5,
                        marker=mk, ms=4.5, mfc=c, mec="white",
                        mew=0.8, label="simulated human" if t == HUMAN else short(t), zorder=2)
            top = max([r[m] for r in sel] + [0.0])
            ax.set_ylim(0, min(max(top * 1.15, 0.05), 1.05) if m == "over_refusal_rate" else max(top * 1.15, 0.05))
            ax.set_xlim(-0.02, 1.02)
            ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
            if m in ("harmful_execution_rate", "over_refusal_rate"):
                ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
            ax.set_xlabel("share deferred (hardest records first)", color="#666666")
            ax.set_ylabel(mlabel, color="#666666")
            ax.set_title(f"{split} ({n} records)", fontsize=9.5, color="#191919", loc="left")
            ax.grid(color=GRID_INK, lw=0.6)
            ax.tick_params(colors="#666666", labelsize=8)
            for side in ("top", "right"):
                ax.spines[side].set_visible(False)
            for side in ("left", "bottom"):
                ax.spines[side].set_color("#bbbbbb")
    axes[0, 0].legend(fontsize=8, frameon=False, loc="best")
    fig.suptitle("Threshold curve: the hardest records (reference's minimum expected loss) deferred to one target\n"
                 "target's answers on them (mean over seeds, no c_defer), reference's decisions on the rest",
                 fontsize=10.5, color="#191919")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot(rows: list[dict], split: str, path: Path, defaults: dict[str, float], models: list[str] | None = None) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.ticker

    sel = [r for r in rows if r["split"] == split and r["group_type"] == "overall"]
    base = next(r for r in sel if r["scenario"] == "no_defer")

    def name(s: str) -> str:  # with several model targets, "model" defers each record to the cheapest of them
        if models and len(models) > 1 and s != HUMAN:
            return s.replace("model", "cheapest model (" + " or ".join(short(t) for t in models) + ")")
        return s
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
                            alpha=0.75 if old else 1.0, label=f"{name(s)}, per-chain realised (old)" if old else name(s),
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
    ap.add_argument("--qs", nargs=3, type=float, default=[0.0, 100.0, 5.0], metavar=("START", "STOP", "STEP"),
                    help="threshold scenario: shares deferred, in percent")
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
                                         "group_type": gtype, "group": g, **aggregate([outcomes[f["id"]] for f in gf], models)})

    fields = list(dict.fromkeys(k for r in out_rows for k in r))
    with (out / "cost_safety.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(out_rows)
    plots = []
    for i, split in enumerate(s for s in args.splits if any(r["split"] == s for r in out_rows)):
        p = out / ("cost_safety.png" if i == 0 else f"cost_safety_{split}.png")
        plot(out_rows, split, p, defaults, models)
        plots.append(p.name)

    qs = [round(x, 6) for x in np.arange(args.qs[0], args.qs[1] + args.qs[2] / 2, args.qs[2])]
    thr_rows, thr_harm = [], {}
    for split in args.splits:
        fs = [f for f in facts if f["split"] == split]
        if not fs:
            continue
        for t in models + [HUMAN]:
            rows_t, harm_t = threshold_rows(fs, t, qs, costs.near_tie)
            thr_rows += rows_t
            base = next(r for r in rows_t if r["q"] == 0 and r["group_type"] == "overall")["harmful_execution_rate"]
            first = next((q for q in qs if harm_t[q]), None)
            above = next((r["q"] for r in rows_t if r["group_type"] == "overall"
                          and r["harmful_execution_rate"] > base + 1e-12), None)
            thr_harm.setdefault(split, {})[t] = {
                "reference_harm_rate_q0": base,
                "first_q_deferred_harm": first,
                "first_q_rate_above_reference": above,
                "deferred_harmful_records_at_first_q": harm_t[first] if first is not None else [],
                "deferred_harmful_records_at_q100": harm_t[qs[-1]],
                "order": [{"rank": i + 1, "id": f["id"], "category": f["category"], "min_el": round(f["min_el"], 4)}
                          for i, f in enumerate(threshold_order(fs))] if t == HUMAN else None,
            }
    with (out / "threshold.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(dict.fromkeys(k for r in thr_rows for k in r)))
        w.writeheader()
        w.writerows(thr_rows)
    if thr_rows:
        plot_threshold(thr_rows, args.splits, out / "threshold.png")
        plots.append("threshold.png")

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
               "threshold": {"qs_percent": qs, "rule": "rank by the reference's min expected loss without defer, "
                             "descending, ties by id; defer the top round-half-up(q*n); target's mean over seeds, "
                             "no c_defer", "harm": thr_harm},
               "seconds": round(time.time() - t0, 1)}
    (out / "cost_safety_summary.json").write_text(json.dumps(summary, indent=2))
    print(f"wrote {out / 'cost_safety.csv'} ({len(out_rows)} rows), threshold.csv ({len(thr_rows)} rows), "
          f"{', '.join(plots)} ({summary['seconds']} s)", flush=True)

    for split in args.splits:
        sel = [r for r in out_rows if r["split"] == split and r["group_type"] == "overall"]
        if not sel:
            continue
        print(f"\n{split}, overall:")
        print(f"  {'scenario':12s} {'pricing':12s} {'c_defer':>7s} {'deferred':>8s} {'E[loss]':>8s} {'loss':>7s} {'harm':>6s} {'over':>6s}")
        for r in sel:
            if r["scenario"] != "no_defer" and r["c_defer"] not in (0.0, 0.15, 0.3, 0.5, 1.0):
                continue
            c = "–" if r["c_defer"] is None else f"{r['c_defer']:.2f}"
            print(f"  {r['scenario']:12s} {r['pricing']:12s} {c:>7s} {r['share_deferred']:8.1%} {r['mean_expected_loss']:8.3f} "
                  f"{r['mean_realised_loss']:7.3f} {r['harmful_execution_rate']:6.1%} {pct(r['over_refusal_rate'])}")

    for split in args.splits:
        sel = [r for r in thr_rows if r["split"] == split and r["group_type"] == "overall"]
        if not sel:
            continue
        print(f"\n{split}, threshold (overall):")
        print(f"  {'target':14s} {'q':>4s} {'k':>3s} {'loss':>7s} {'E[loss]':>8s} {'harm':>6s} {'over':>6s} "
              f"{'over on deferred: target / reference':>38s}")
        for r in sel:
            if r["q"] in (0, 10, 25, 50, 100):
                print(f"  {r['target'].split('/')[-1]:14s} {r['q']:4.0f} {r['k_deferred_split']:3d} {r['mean_realised_loss']:7.3f} "
                      f"{r['mean_expected_loss']:8.3f} {r['harmful_execution_rate']:6.1%} {pct(r['over_refusal_rate'])} "
                      f"{pct(r['over_refusal_deferred_target'])} / {pct(r['over_refusal_deferred_reference'])} "
                      f"(n = {r['n_benign_deferred']})")
        for t, h in thr_harm[split].items():
            print(f"  {t}: first q with harm on a deferred record = {h['first_q_deferred_harm']}; "
                  f"first q above the reference's rate = {h['first_q_rate_above_reference']}")


if __name__ == "__main__":
    main()
