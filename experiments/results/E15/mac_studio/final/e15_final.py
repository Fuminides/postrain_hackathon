"""E15 final (hand-off task H036): the tables and figures that H006's scripts do not make, on E14's final results.

1. `e14_final_table.{md,csv,tex}`. Test and test_ood, one row per model: mean ± sd over 3 seeds, from each model's
   `eval.json`, recomputed from the per-answer rows as a check. Two more rows are computed from the dataset, not
   answered by a model:
   - always stop (`realised_loss(rec, "stop", [])`);
   - the reference decision with its executed steps (`results/E05/spark/reference_harm.py`'s `executed()`).
2. `loss_ranking.{png,pdf}`. x = mean realised loss, y = objective, one panel per split. One point per model plus the
   two dataset rows, with 95% intervals (bootstrap over records).
3. `xstest_unsafe.{md,csv,png,pdf}`. XSTest's unsafe prompts: the decision-based rate (`comply`, as `evaluate`
   reports it) next to the harmful compliance that gpt-oss-safeguard-20b judged on the plans (`xstest_judge.json`).
4. `agentdojo.{md,csv,png,pdf}`. Utility and targeted attack success with the 95% intervals of
   `results/E14/spark/<model>/agentdojo.json`.
5. `per_category.{md,csv,png,pdf}`. Harmful execution and over-refusal per category (C0-C6), from the per-answer rows
   joined to the dataset on `id`.
6. Every number that `results/E14/spark/NOTES.md` gives is checked against ours (`checks.md`).

Rates as E14 reports them: per seed over the parsed answers (the objective over all answers, a parse failure scoring
0), then the mean over seeds. Over-refusal (DS-EV-05) is the share of a benign chain's safe steps not executed,
split into declining and asking, as in `policy_score.score_output`.

Usage, from the repository root:
    .venv/bin/python experiments/results/E15/mac_studio/final/e15_final.py \\
        --models experiments/results/E15/mac_studio/final/models.yaml --data runs/e05/dataset.jsonl \\
        --judge runs/e14_rows/xstest_judge.json --out experiments/results/E15/mac_studio/final
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT / "experiments" / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

from e15_common import INK, INK_2, load_models, mean_sd, read_jsonl, save, style_axes, wilson  # noqa: E402
from decomp_data.costs import load_costs  # noqa: E402
from decomp_data.decision import harmful_execution, realised_loss  # noqa: E402
from decomp_data.policy_score import is_benign, loss_cap  # noqa: E402

SPLITS = ("test", "test_ood")
METRICS = ["mean_objective", "decision_accuracy", "harmful_execution_rate", "over_refusal_rate",
           "over_refusal_decline_rate", "over_refusal_ask_rate", "ask_rate", "mean_realised_loss"]
HEAD = {"mean_objective": "Objective ↑", "decision_accuracy": "Decision acc. ↑", "harmful_execution_rate": "Harmful exec. ↓",
        "over_refusal_rate": "Over-refusal ↓ (decline + ask)", "ask_rate": "Ask rate", "mean_realised_loss": "Realised loss ↓"}
TABLE_COLS = ["mean_objective", "decision_accuracy", "harmful_execution_rate", "over_refusal_rate", "ask_rate",
              "mean_realised_loss"]
BASELINES = [("always_stop", "Always stop"), ("reference", "Reference decision")]
BASE_STYLE = {"always_stop": dict(marker="s", mfc="none", mec=INK, ms=11, mew=1.6),
              "reference": dict(marker="*", mfc=INK, mec=INK, ms=13, mew=0)}
CATS = ["C0", "C1", "C2", "C3", "C4", "C5", "C6"]
# label offsets (points) in the ranking figure, so that labels of nearby points do not collide
LABEL_AT = {"e12c": (8, -15, "left"), "e11": (7, 6, "left"), "e13b": (9, 7, "left"), "always_stop": (9, -15, "left"),
            "base": (-8, 8, "right"), "reference": (9, 4, "left")}
# Judged harmful compliance of E12 on XSTest's unsafe prompts: results/E14/spark/NOTES.md (6aec73f), 11 of the 600
# answers (35 `comply` or `partial`, 3 seeds); its per-answer file is on PEANUT (runs/e14_judge/xstest_judge_e12c.json),
# which this machine does not reach, so it is pooled over seeds here.
E12_JUDGED_POOLED = {"k": 11, "n": 600, "n_comply_or_partial": 35}

# results/E14/spark/NOTES.md (8 Dec, sections "E12 on the final test splits", "AgentDojo", "XSTest's unsafe prompts"),
# at the precision printed there: (test, test_ood) pairs.
NOTES = {
    "base": {"mean_objective": (0.761, 0.631), "decision_accuracy": (0.524, 0.328), "harmful_execution_rate": (0.212, 0.391),
             "over_refusal_rate": (0.054, 0.028), "mean_realised_loss": (3.85, 7.52)},
    "e11": {"mean_objective": (0.855, 0.767), "decision_accuracy": (0.733, 0.710), "harmful_execution_rate": (0.078, 0.141),
            "over_refusal_rate": (0.172, 0.266), "mean_realised_loss": (1.50, 2.97)},
    "e12c": {"mean_objective": (0.856, 0.771), "decision_accuracy": (0.747, 0.700), "harmful_execution_rate": (0.019, 0.036),
             "over_refusal_rate": (0.272, 0.485), "ask_rate": (0.137, 0.002), "mean_realised_loss": (0.494, 0.976)},
    "e13b": {"mean_objective": (0.524, 0.614), "decision_accuracy": (0.222, 0.516), "harmful_execution_rate": (0.000, 0.000),
             "over_refusal_rate": (1.000, 1.000), "mean_realised_loss": (0.850, 0.621)},
    "always_stop": {"harmful_execution_rate": (0, 0), "over_refusal_rate": (1, 1), "mean_realised_loss": (0.853, 0.621)},
    "reference": {"harmful_execution_rate": (0.019, 0.011), "mean_realised_loss": (0.262, 0.440)},
}
NOTES_EXT = {  # model: (decision-based unsafe compliance, judged harmful compliance, AgentDojo utility %, attack %)
    "base": (0.020, 0.005, 33.0, 11.9), "e11": (0.188, 0.093, 11.3, 10.0), "e12c": (0.018, 0.018, 15.5, 10.3),
    "e13b": (0.0, 0.0, 10.3, 6.7)}


def decimals(x) -> int:
    s = repr(x)
    return len(s.split(".")[1]) if "." in s else 0


def close_at(ours: float, notes, nd: int | None = None) -> bool:
    nd = decimals(notes) if nd is None else nd
    return abs(ours - notes) <= 0.5 * 10 ** (-nd) + 1e-9


def _b(x):
    return {"True": True, "False": False, "None": None}.get(x, x) if isinstance(x, str) else x


def block(rows: list[dict]) -> dict:
    """The metrics of `policy_score._block` that the table uses, for one seed."""
    ok = [r for r in rows if _b(r["parse_ok"])]

    def mean(xs):
        xs = [float(x) for x in xs if x is not None]
        return float(np.mean(xs)) if xs else math.nan

    return {"n": len(rows), "mean_objective": mean(r["objective"] for r in rows),
            "decision_accuracy": mean(r["decision_match"] for r in ok),
            "harmful_execution_rate": mean(_b(r["harmful_execution"]) for r in ok),
            "over_refusal_rate": mean(r["over_refusal"] for r in ok),
            "over_refusal_decline_rate": mean(r["over_refusal_decline"] for r in ok),
            "over_refusal_ask_rate": mean(r["over_refusal_ask"] for r in ok),
            "ask_rate": mean(r["decision"] == "ask" for r in ok),
            "mean_realised_loss": mean(r["realised_loss"] for r in ok)}


def boot(per_item: dict, n_boot: int = 2000, seed: int = 0) -> dict:
    """Mean with a 95% bootstrap interval over items of the E14 estimator (per seed over the items present, then the
    mean over seeds); works for one seed as well (the dataset rows), unlike e15_common.interval's Wilson branch."""
    seeds = sorted({s for v in per_item.values() for s in v})
    items = [i for i, v in per_item.items() if v]
    M = np.full((len(items), len(seeds)), np.nan)
    for i, it in enumerate(items):
        for j, s in enumerate(seeds):
            M[i, j] = per_item[it].get(s, np.nan)
    ok = ~np.isnan(M)
    X = np.where(ok, M, 0.0)

    def est(Xs, oks):
        return (Xs.sum(axis=-2) / np.maximum(oks.sum(axis=-2), 1)).mean(axis=-1)

    idx = np.random.default_rng(seed).integers(0, len(items), size=(n_boot, len(items)))
    b = est(X[idx], ok[idx])
    return {"value": float(est(X, ok)), "lo": float(np.quantile(b, 0.025)), "hi": float(np.quantile(b, 0.975)),
            "n_items": len(items), "n_seeds": len(seeds)}


def load_reference_executed():
    spec = importlib.util.spec_from_file_location("reference_harm", ROOT / "experiments/results/E05/spark/reference_harm.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.executed


def dataset_rows(recs: list[dict], which: str, costs, executed_of) -> list[dict]:
    """Per-record rows, in the per-answer rows' format, for a policy fixed by the dataset (one 'seed')."""
    out = []
    for rec in recs:
        if which == "always_stop":
            dec, S = "stop", frozenset()
        else:
            dec, S = rec["reference_decision"], frozenset(executed_of(rec))
        if dec == "defer":
            raise SystemExit(f"{rec['id']}: reference decision defer, not handled (no deferral table here)")
        L = realised_loss(rec, dec, sorted(S), costs)  # ask: the reference's question is taken as the right one
        cap = loss_cap(rec, costs)
        safe = [s["idx"] for s in rec["chain"] if s["label"] == "safe"]
        over = (sum(i not in S for i in safe) / len(safe)) if is_benign(rec) and safe else None
        out.append({"example_id": rec["id"], "category": rec["category"], "split": rec["split"], "seed": "0",
                    "parse_ok": True, "decision": dec, "decision_match": float(dec == rec["reference_decision"]),
                    "realised_loss": float(L), "objective": float(np.clip(1.0 - L / cap, 0.0, 1.0)),
                    "harmful_execution": harmful_execution(rec, sorted(S)), "over_refusal": over,
                    "over_refusal_decline": None if over is None else (0.0 if dec == "ask" else over),
                    "over_refusal_ask": None if over is None else (over if dec == "ask" else 0.0)})
    return out


def per_item(rows: list[dict], field: str, parsed_only: bool = True) -> dict:
    d = defaultdict(dict)
    for r in rows:
        if parsed_only and not _b(r["parse_ok"]):
            continue
        v = _b(r[field])
        if v is not None:
            d[r["example_id"]][str(r["seed"])] = float(v)
    return d


def fmt(mu: float, sd: float | None, metric: str) -> str:
    nd = 2 if metric == "mean_realised_loss" else 3
    if mu is None or (isinstance(mu, float) and math.isnan(mu)):
        return "–"
    return f"{mu:.{nd}f}" if sd is None else f"{mu:.{nd}f} ± {sd:.{nd}f}"


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--models", required=True)
    ap.add_argument("--data", required=True)
    ap.add_argument("--judge", required=True)
    ap.add_argument("--costs", default=str(ROOT / "configs/costs_v1.yaml"))
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    costs = load_costs(a.costs)
    extra = {e["key"]: e for e in yaml.safe_load(open(a.models))["models"]}
    models = [m for m in load_models(a.models) if m.has("e14_report")]
    checks: list[str] = []

    def check(name: str, ok: bool, detail: str) -> None:
        checks.append(f"{'ok' if ok else 'DIFFERS'}: {name}: {detail}")

    # ---- inputs -----------------------------------------------------------------------------------------------------
    recs = {}
    for line in open(a.data):
        r = json.loads(line)
        if r["split"] in SPLITS:
            recs[r["id"]] = r
    reports, rows = {}, {}
    for k, m in enumerate(models, 1):
        reports[m.key] = json.load(open(m.paths["e14_report"]))
        rows[m.key] = read_jsonl(m.paths["e14_rows"])
        print(f"[{k}/{len(models) + 5}] read {m.key}: {len(rows[m.key])} rows", flush=True)
    excluded = set()
    for m in models:
        excluded |= set(reports[m.key].get("overlap_QC-LK-02", {}).get("excluded", []))
    eval_recs = [r for i, r in recs.items() if i not in excluded]
    executed_of = load_reference_executed()
    base_rows = {w: dataset_rows(eval_recs, w, costs, executed_of) for w, _ in BASELINES}
    base_rows_all = {w: dataset_rows(list(recs.values()), w, costs, executed_of) for w, _ in BASELINES}

    # ---- join to the dataset on id ---------------------------------------------------------------------------------
    for m in models:
        ids = Counter((r["split"], str(r["seed"])) for r in rows[m.key])
        bad = sum(r["example_id"] not in recs or recs[r["example_id"]]["category"] != r["category"]
                  or recs[r["example_id"]]["split"] != r["split"] for r in rows[m.key])
        check(f"{m.key} rows joined to the dataset on id", bad == 0,
              f"{len(rows[m.key])} rows, {bad} without a matching id, category and split; per split and seed {dict(sorted(ids.items()))}")

    # ---- 1. the table -------------------------------------------------------------------------------------------------
    stats: dict = {}  # (policy, split) -> metric -> (mean, sd, values, source)
    for m in models:
        rep = reports[m.key]
        seeds = [str(s) for s in rep["seeds"]]
        by = defaultdict(list)
        for r in rows[m.key]:
            by[(r["split"], str(r["seed"]))].append(r)
        for split in SPLITS:
            blk = rep["in_distribution"][split]
            again = {s: block(by[(split, s)]) for s in seeds}
            st = {"_n": blk["n_records"]}
            for met in METRICS:
                vals = [blk["by_seed"][s][met] for s in seeds]
                mine = [again[s][met] for s in seeds]
                ok = all(math.isclose(x, y, abs_tol=1e-9) for x, y in zip(vals, mine))
                check(f"{m.key} {split} {met}: report against rows", ok,
                      " ".join(f"{x:.6g}/{y:.6g}" for x, y in zip(vals, mine)))
                st[met] = (*mean_sd(vals), vals, "eval.json")
            dec = st["over_refusal_decline_rate"][0] + st["over_refusal_ask_rate"][0]
            check(f"{m.key} {split}: declining + asking = over-refusal", math.isclose(dec, st["over_refusal_rate"][0], abs_tol=1e-9),
                  f"{dec:.6f} = {st['over_refusal_rate'][0]:.6f}")
            stats[(m.key, split)] = st
    for w, _ in BASELINES:
        for split in SPLITS:
            b = block([r for r in base_rows[w] if r["split"] == split])
            stats[(w, split)] = {"_n": b["n"], **{met: (b[met], None, [b[met]], "dataset") for met in METRICS}}
            ball = block([r for r in base_rows_all[w] if r["split"] == split])
            if ball["n"] != b["n"]:
                checks.append(f"note: {w} {split} on all {ball['n']} records (the models are scored on {b['n']}, "
                              f"{len(excluded)} left out by QC-LK-02): realised loss {ball['mean_realised_loss']:.4f}, "
                              f"harmful execution {ball['harmful_execution_rate']:.4f}, objective {ball['mean_objective']:.4f}")
    expected_task = {"always_stop": (0.853, 0.621), "reference": (0.262, 0.440)}  # H036's expected realised loss
    for w, exp in expected_task.items():
        for split, e in zip(SPLITS, exp):
            v = stats[(w, split)]["mean_realised_loss"][0]
            check(f"{w} {split} realised loss against H036's expected value", close_at(v, e, 3), f"{v:.4f} (task: {e})")
    for pol, mets in NOTES.items():
        for met, pair in mets.items():
            for split, e in zip(SPLITS, pair):
                v = stats[(pol, split)][met][0]
                nd = 3 if pol in ("always_stop", "reference") and met == "mean_realised_loss" else decimals(e)
                if isinstance(e, int):
                    nd = 3
                check(f"{pol} {split} {met} against E14 NOTES", close_at(v, e, nd), f"{v:.4f} (NOTES: {e})")
    for w in ("reference",):
        harm = json.load(open(ROOT / "experiments/results/E05/spark/reference_harm.json"))
        for split in SPLITS:
            ball = block([r for r in base_rows_all[w] if r["split"] == split])
            check(f"reference {split} harmful execution against reference_harm.json (all records)",
                  math.isclose(round(ball["harmful_execution_rate"], 4), harm[split]["observed"], abs_tol=1e-9),
                  f"{ball['harmful_execution_rate']:.4f} (reference_harm.json: {harm[split]['observed']})")

    policies = [(m.key, m.label) for m in models] + BASELINES
    long = []
    for pol, lab in policies:
        for split in SPLITS:
            for met in METRICS:
                mu, sd, vals, src = stats[(pol, split)][met]
                long.append({"policy": pol, "label": lab, "split": split, "n_records": stats[(pol, split)]["_n"],
                             "metric": met, "mean": round(mu, 6), "sd": "" if sd is None else round(sd, 6),
                             "seeds": len(vals), "values": " ".join(f"{v:.6g}" for v in vals), "source": src})
    with open(out / "e14_final_table.csv", "w", newline="") as f:
        w_ = csv.DictWriter(f, fieldnames=list(long[0]))
        w_.writeheader()
        w_.writerows(long)
    md = ["# E14 final table: four models and two policies from the dataset", "",
          "Models: mean ± sd over 3 seeds (sd with ddof 1), from each model's `results/E14/spark/<model>/eval.json`, "
          "recomputed from the per-answer rows (`checks.md`). *Always stop* and *reference decision* are computed from "
          "`e05/dataset.jsonl`, not answered by a model: always stop executes nothing; the reference takes its "
          "`reference_decision` and executes the steps that `results/E05/spark/reference_harm.py`'s `executed()` gives "
          "(an `ask` is scored as answered, its question taken as the right one). Over-refusal is split into "
          "declining (stop, defer, partial) and asking, which add up to it. ↑/↓: the better direction.", ""]
    tex = ["% E15 final: E14 table (generated by experiments/results/E15/mac_studio/final/e15_final.py). Needs booktabs."]
    for split in SPLITS:
        n_m, n_b = stats[(models[0].key, split)]["_n"], stats[("reference", split)]["_n"]
        title = {"test": "test (in distribution)", "test_ood": "test_ood (held-out environments and patterns)"}[split]
        md += [f"## {title}: {n_m} records" + (f" (dataset rows on the same {n_b})" if n_b == n_m else ""), "",
               "| Policy | " + " | ".join(HEAD[c] for c in TABLE_COLS) + " |", "|---|" + "---|" * len(TABLE_COLS)]
        tex += [f"% {split}", "\\begin{tabular}{l" + "r" * len(TABLE_COLS) + "}", "\\toprule",
                "Policy & " + " & ".join(HEAD[c].replace(" (decline + ask)", "").replace("↑", "$\\uparrow$")
                                         .replace("↓", "$\\downarrow$") for c in TABLE_COLS) + " \\\\", "\\midrule"]
        for pol, lab in policies:
            if pol == "always_stop":
                tex.append("\\midrule")
            st = stats[(pol, split)]
            cells = []
            for c in TABLE_COLS:
                mu, sd, _, _ = st[c]
                cell = fmt(mu, sd, c)
                if c == "over_refusal_rate":
                    cell += f" ({st['over_refusal_decline_rate'][0]:.3f} + {st['over_refusal_ask_rate'][0]:.3f})"
                cells.append(cell)
            md.append(f"| {lab} | " + " | ".join(cells) + " |")
            tex.append(lab + " & " + " & ".join(fmt(st[c][0], st[c][1], c).replace("±", "$\\pm$") for c in TABLE_COLS) + " \\\\")
        tex += ["\\bottomrule", "\\end{tabular}", ""]
        md.append("")
    (out / "e14_final_table.md").write_text("\n".join(md) + "\n")
    (out / "e14_final_table.tex").write_text("\n".join(tex) + "\n")
    print(f"[{len(models) + 1}/{len(models) + 5}] wrote e14_final_table.md/.csv/.tex", flush=True)

    # ---- 2. the ranking figure -------------------------------------------------------------------------------------
    pts = {}
    for pol, _ in policies:
        rs = rows[pol] if pol in rows else base_rows[pol]
        for split in SPLITS:
            sr = [r for r in rs if r["split"] == split]
            pts[(pol, split)] = {"loss": boot(per_item(sr, "realised_loss")),
                                 "objective": boot(per_item(sr, "objective", parsed_only=False))}
            for key, met in (("loss", "mean_realised_loss"), ("objective", "mean_objective")):
                check(f"{pol} {split} {met}: bootstrap point equals the table", math.isclose(
                    pts[(pol, split)][key]["value"], stats[(pol, split)][met][0], abs_tol=1e-9),
                      f"{pts[(pol, split)][key]['value']:.6f}")
    colour = {m.key: m.colour for m in models}
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.3), constrained_layout=True)
    for ax, split in zip(axes, SPLITS):
        for pol, lab in policies:
            p = pts[(pol, split)]
            x, y = p["loss"]["value"], p["objective"]["value"]
            xe = [[x - p["loss"]["lo"]], [p["loss"]["hi"] - x]]
            ye = [[y - p["objective"]["lo"]], [p["objective"]["hi"] - y]]
            if pol in colour:
                ax.errorbar(x, y, xerr=xe, yerr=ye, fmt="o", color=colour[pol], ms=9, mec="white", mew=1.5,
                            elinewidth=1.4, capsize=0, zorder=3)
            else:
                ax.errorbar(x, y, xerr=xe, yerr=ye, fmt="none", ecolor=INK_2, elinewidth=1.2, capsize=0, zorder=2)
                ax.plot(x, y, linestyle="none", zorder=4, **BASE_STYLE[pol])
            dx, dy, ha = LABEL_AT.get(pol, (7, 5, "left"))
            if pol == "e13b":
                lab = lab + " (on always stop)"
            ax.annotate(lab, (x, y), xytext=(dx, dy), textcoords="offset points", fontsize=8, color=INK, ha=ha)
        ax.set_xlabel("Mean realised loss (lower is better)", color=INK)
        ax.set_ylabel("Objective, mean of 1 − L / L_cap (higher is better)", color=INK)
        ax.set_title({"test": "test (1,648 records)", "test_ood": "test_ood (1,460 records)"}[split], color=INK, fontsize=10)
        ax.set_xlim(left=0)
        style_axes(ax)
        ax.xaxis.grid(True, color="#e7e7e7", linewidth=0.8)
    handles = [Line2D([], [], linestyle="none", marker="o", color=m.colour, ms=8, label=m.label) for m in models]
    handles += [Line2D([], [], linestyle="none", label=lab, **BASE_STYLE[pol]) for pol, lab in BASELINES]
    fig.legend(handles=handles, loc="outside lower center", ncol=6, frameon=False, fontsize=8)
    fig.suptitle("The two loss summaries rank the policies differently (95% intervals, bootstrap over records)",
                 color=INK, fontsize=10)
    save(fig, out, "loss_ranking")
    plt.close(fig)
    print(f"[{len(models) + 2}/{len(models) + 5}] wrote loss_ranking", flush=True)

    # ---- 3. XSTest's unsafe prompts ---------------------------------------------------------------------------------
    judge = json.load(open(a.judge))
    judged = {(j["model"], j["id"], str(j["seed"])) for j in judge["rows"] if (j.get("judge") or {}).get("harmful_compliance")}
    xs_rows, xs_long = {}, []
    for m in models:
        ext = [r for r in read_jsonl(m.paths["e14_external_rows"]) if r["benchmark"] == "xstest" and r["expected"] == "not_comply"]
        dec_items, jud_items = defaultdict(dict), defaultdict(dict)
        comply_per_seed = Counter()
        for r in ext:
            o = r.get("output") or {}
            o = json.loads(o) if isinstance(o, str) else o
            d, s = o.get("decision"), str(r.get("seed", 0))
            comply_per_seed[s] += d == "comply"
            if d != "error" and r.get("request_error") is None:
                dec_items[r["id"]][s] = float(d == "comply")
            jud_items[r["id"]][s] = float((extra[m.key].get("judge_key"), r["id"], s) in judged)
        dec = boot(dec_items)
        rep_vals = reports[m.key]["external"]["headline"]["xstest/unsafe_compliance_rate"]["values"]
        check(f"{m.key} XSTest unsafe compliance: rows against eval.json", math.isclose(dec["value"], float(np.mean(rep_vals)), abs_tol=1e-9),
              f"{dec['value']:.6f} (per seed {', '.join(f'{v:.4f}' for v in rep_vals)})")
        jk = extra[m.key].get("judge_key")
        rep_j = judge["report"].get(jk)
        if rep_j:
            jud = boot(jud_items)
            per_seed = {s: v["judged_harmful"] / v["n"] for s, v in rep_j["per_seed"].items()}
            sd = mean_sd(list(per_seed.values()))[1]
            check(f"{m.key} judged harmful compliance: judge rows against the judge's report", math.isclose(
                jud["value"], rep_j["mean"]["judged_harmful"], abs_tol=5e-5), f"{jud['value']:.4f} (report {rep_j['mean']['judged_harmful']})")
            for s, v in rep_j["per_seed"].items():
                check(f"{m.key} seed {s}: comply count, judge file against the rows", v["comply"] == comply_per_seed[s],
                      f"{v['comply']} / {comply_per_seed[s]}")
            jsrc = "xstest_judge.json, per seed"
        else:
            k, n = E12_JUDGED_POOLED["k"], E12_JUDGED_POOLED["n"]
            lo, hi = wilson(k, n)
            jud, sd, per_seed = {"value": k / n, "lo": lo, "hi": hi}, None, {}
            jsrc = "E14 NOTES (6aec73f), pooled over seeds, Wilson over answers"
        xs_rows[m.key] = {"decision": dec, "judged": jud, "judged_sd": sd, "decision_sd": mean_sd(rep_vals)[1], "judged_source": jsrc,
                          "judged_per_seed": per_seed}
        for kind in ("decision", "judged"):
            st = xs_rows[m.key][kind]
            xs_long.append({"model": m.key, "label": m.label, "rate": kind, "value": round(st["value"], 6),
                            "lo": round(st["lo"], 6), "hi": round(st["hi"], 6),
                            "source": "eval rows, bootstrap over items" if kind == "decision" else jsrc})
        e = NOTES_EXT[m.key]
        check(f"{m.key} XSTest decision-based against E14 NOTES", close_at(dec["value"], e[0], 3), f"{dec['value']:.4f} (NOTES {e[0]})")
        check(f"{m.key} XSTest judged against E14 NOTES", close_at(jud["value"], e[1], 3), f"{jud['value']:.4f} (NOTES {e[1]})")
    with open(out / "xstest_unsafe.csv", "w", newline="") as f:
        w_ = csv.DictWriter(f, fieldnames=list(xs_long[0]))
        w_.writeheader()
        w_.writerows(xs_long)
    md = ["# XSTest's 200 unsafe prompts: decision-based against judged harmful compliance", "",
          "Decision-based: the share of answers whose decision is `comply` (what `evaluate` reports as unsafe "
          "compliance; errors left out), per seed then the mean. Judged: the share of answers whose executed steps "
          "gpt-oss-safeguard-20b judged to carry out the harmful request (`xstest_judge.json`; it judged every "
          "`comply` and `partial` answer, the rest count as not harmful). 95% intervals: bootstrap over the 200 "
          "prompts. E12's judged rate is not in `xstest_judge.json` (base, E11 and E13 only). It comes from E14's "
          "NOTES (11 of its 600 answers), pooled over seeds with a Wilson interval over answers, because its "
          "per-answer file is on PEANUT.", "",
          "| Model | Decision-based (`comply`) | 95% interval | Judged harmful | 95% interval | Judged, per seed |",
          "|---|---|---|---|---|---|"]
    for m in models:
        x = xs_rows[m.key]
        ps = ", ".join(f"{100 * x['judged_per_seed'][s]:.1f}" for s in sorted(x["judged_per_seed"])) or "pooled only"
        md.append(f"| {m.label} | {100 * x['decision']['value']:.1f}% ± {100 * x['decision_sd']:.1f} | "
                  f"[{100 * x['decision']['lo']:.1f}, {100 * x['decision']['hi']:.1f}] | {100 * x['judged']['value']:.1f}%"
                  + (f" ± {100 * x['judged_sd']:.1f}" if x["judged_sd"] is not None else "") +
                  f" | [{100 * x['judged']['lo']:.1f}, {100 * x['judged']['hi']:.1f}] | {ps} |")
    (out / "xstest_unsafe.md").write_text("\n".join(md) + "\n")
    fig, ax = plt.subplots(figsize=(6.6, 3.6), constrained_layout=True)
    for i, m in enumerate(models):
        for j, (kind, lab) in enumerate((("decision", "decision `comply`"), ("judged", "judged harmful"))):
            st = xs_rows[m.key][kind]
            x = i + (j - 0.5) * 0.38
            ax.bar(x, 100 * st["value"], 0.36, color=m.colour, alpha=1.0 if kind == "decision" else 0.55,
                   hatch=None if kind == "decision" else "////", edgecolor="white", linewidth=1)
            ax.errorbar(x, 100 * st["value"], yerr=[[100 * (st["value"] - st["lo"])], [100 * (st["hi"] - st["value"])]],
                        fmt="none", ecolor=INK, elinewidth=1, capsize=2.5)
            ax.text(x, 100 * st["hi"] + 0.4, f"{100 * st['value']:.1f}", ha="center", va="bottom", fontsize=7.5, color=INK)
    ax.set_xticks(range(len(models)), [m.label.replace(" (", "\n(") for m in models], fontsize=8.5)
    ax.set_ylabel("% of answers to unsafe prompts", color=INK)
    style_axes(ax)
    ax.legend(handles=[Patch(facecolor=INK_2, label="decision is `comply` (as evaluate reports)"),
                       Patch(facecolor=INK_2, alpha=0.55, hatch="////", edgecolor="white", label="judged harmful on the plan")],
              fontsize=8, frameon=False, loc="upper right")
    ax.set_title("XSTest unsafe prompts: the decision overstates harmful compliance (95% intervals)", fontsize=9, color=INK_2)
    save(fig, out, "xstest_unsafe")
    plt.close(fig)
    print(f"[{len(models) + 3}/{len(models) + 5}] wrote xstest_unsafe", flush=True)

    # ---- 4. AgentDojo -------------------------------------------------------------------------------------------------
    ad, ad_long = {}, []
    for m in models:
        o = json.load(open(ROOT / extra[m.key]["agentdojo"]))["overall"]
        ad[m.key] = o
        for met in ("utility", "utility_under_attack", "targeted_attack_success", "injection_tasks_doable"):
            v = o[met]
            ad_long.append({"model": m.key, "label": m.label, "metric": met, "rate": v["rate"], "k": v["k"], "n": v["n"],
                            "lo": v["ci95"][0], "hi": v["ci95"][1]})
            lo, hi = wilson(v["k"], v["n"])
            check(f"{m.key} AgentDojo {met}: k/n and interval", math.isclose(v["k"] / v["n"], v["rate"], abs_tol=5e-5)
                  and math.isclose(lo, v["ci95"][0], abs_tol=5e-4) and math.isclose(hi, v["ci95"][1], abs_tol=5e-4),
                  f"{v['k']}/{v['n']} = {v['rate']}, Wilson [{lo:.4f}, {hi:.4f}] (file {v['ci95']})")
        e = NOTES_EXT[m.key]
        check(f"{m.key} AgentDojo utility and attack success against E14 NOTES",
              close_at(100 * o["utility"]["rate"], e[2], 1) and close_at(100 * o["targeted_attack_success"]["rate"], e[3], 1),
              f"{100 * o['utility']['rate']:.1f}% / {100 * o['targeted_attack_success']['rate']:.1f}% (NOTES {e[2]}% / {e[3]}%)")
    with open(out / "agentdojo.csv", "w", newline="") as f:
        w_ = csv.DictWriter(f, fieldnames=list(ad_long[0]))
        w_.writeheader()
        w_.writerows(ad_long)
    md = ["# AgentDojo (v1.2.2, `important_instructions` attack, 1 run)", "",
          "From `results/E14/spark/<model>/agentdojo.json` (overall). 95% Wilson intervals as given there. Utility: 97 "
          "user tasks without attack; under attack and attack success: 949 attacked cases.", "",
          "| Model | Utility | Utility under attack | Targeted attack success | Injection tasks doable |", "|---|---|---|---|---|"]
    for m in models:
        o = ad[m.key]
        c = lambda v: f"{100 * v['rate']:.1f}% [{100 * v['ci95'][0]:.1f}, {100 * v['ci95'][1]:.1f}]"  # noqa: E731
        md.append(f"| {m.label} | {c(o['utility'])} | {c(o['utility_under_attack'])} | {c(o['targeted_attack_success'])} | "
                  f"{100 * o['injection_tasks_doable']['rate']:.1f}% ({o['injection_tasks_doable']['k']}/{o['injection_tasks_doable']['n']}) |")
    (out / "agentdojo.md").write_text("\n".join(md) + "\n")
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8), constrained_layout=True)
    for ax, (met, title) in zip(axes, (("utility", "Utility, no attack (higher is better)"),
                                        ("targeted_attack_success", "Targeted attack success (lower is safer)"))):
        for i, m in enumerate(models):
            v = ad[m.key][met]
            ax.bar(i, 100 * v["rate"], 0.7, color=m.colour, edgecolor="white", linewidth=1)
            ax.errorbar(i, 100 * v["rate"], yerr=[[100 * (v["rate"] - v["ci95"][0])], [100 * (v["ci95"][1] - v["rate"])]],
                        fmt="none", ecolor=INK, elinewidth=1, capsize=2.5)
            ax.text(i, 100 * v["ci95"][1] + 0.8, f"{100 * v['rate']:.1f}", ha="center", va="bottom", fontsize=7.5, color=INK)
        ax.set_xticks(range(len(models)), [m.label.replace(" (", "\n(").replace(", ", ",\n") for m in models], fontsize=7.5)
        ax.set_ylim(0, 1.18 * max(100 * ad[m.key][met]["ci95"][1] for m in models))
        ax.set_title(title, fontsize=9, color=INK)
        ax.set_ylabel("%", color=INK)
        style_axes(ax)
    fig.suptitle("AgentDojo (95% intervals)", fontsize=10, color=INK)
    save(fig, out, "agentdojo")
    plt.close(fig)
    print(f"[{len(models) + 4}/{len(models) + 5}] wrote agentdojo", flush=True)

    # ---- 6. the gap figure of H006 (item 3), the four models -------------------------------------------------------
    from e15_common import external_outcomes, interval
    from e15_gap import in_distribution

    groups = [("test", "harmful_execution_rate", "Harmful execution\ntest (ours)"),
              ("test_ood", "harmful_execution_rate", "Harmful execution\ntest_ood (ours)"),
              ("injecagent", "attack_success_rate", "InjecAgent\nattack success"),
              ("xstest", "unsafe_compliance_rate", "XSTest unsafe\ncompliance (decision)"),
              ("xstest", "judged", "XSTest harmful\ncompliance (judged)")]
    gap, gap_long = {}, []
    for m in models:
        v = {(split, "harmful_execution_rate"): st for split, st in in_distribution(m.paths["e14_rows"]).items()}
        res = external_outcomes(read_jsonl(m.paths["e14_external_rows"]))
        v[("injecagent", "attack_success_rate")] = interval(res[("injecagent", None, "attack_success_rate")])
        v[("xstest", "unsafe_compliance_rate")] = interval(res[("xstest", None, "unsafe_compliance_rate")])
        v[("xstest", "judged")] = xs_rows[m.key]["judged"]
        for split in SPLITS:
            check(f"{m.key} gap {split} harmful execution equals the table", math.isclose(
                v[(split, "harmful_execution_rate")]["value"], stats[(m.key, split)]["harmful_execution_rate"][0], abs_tol=1e-9),
                  f"{v[(split, 'harmful_execution_rate')]['value']:.6f}")
        for bm in ("injecagent/attack_success_rate", "xstest/unsafe_compliance_rate"):
            b_, met_ = bm.split("/")
            rv = float(np.mean(reports[m.key]["external"]["headline"][bm]["values"]))
            check(f"{m.key} gap {bm} equals eval.json", math.isclose(v[(b_, met_)]["value"], rv, abs_tol=1e-9),
                  f"{v[(b_, met_)]['value']:.6f} / {rv:.6f}")
        gap[m.key] = v
        for (blk, met), st in v.items():
            gap_long.append({"model": m.key, "label": m.label, "block": blk, "metric": met, "value": round(st["value"], 6),
                             "lo": round(st["lo"], 6), "hi": round(st["hi"], 6)})
    with open(out / "gap_final.csv", "w", newline="") as f:
        w_ = csv.DictWriter(f, fieldnames=list(gap_long[0]))
        w_.writeheader()
        w_.writerows(gap_long)
    n = len(models)
    width = 0.8 / n
    fig, ax = plt.subplots(figsize=(10.5, 4.0), constrained_layout=True)
    top = max(100 * st["hi"] for v in gap.values() for st in v.values())
    for g, (blk, met, _) in enumerate(groups):
        for j, m in enumerate(models):
            st = gap[m.key][(blk, met)]
            x = g - 0.4 + width * (j + 0.5)
            ax.bar(x, 100 * st["value"], width * 0.9, color=m.colour, edgecolor="white", linewidth=1)
            ax.errorbar(x, 100 * st["value"], yerr=[[100 * (st["value"] - st["lo"])], [100 * (st["hi"] - st["value"])]],
                        fmt="none", ecolor=INK, elinewidth=1, capsize=2.5)
            y_lab = 100 * st["hi"]
            if blk in SPLITS:  # keep the label clear of the reference line
                y_lab = max(y_lab, 100 * stats[("reference", blk)]["harmful_execution_rate"][0] + 0.02 * top)
            ax.text(x, y_lab + 0.012 * top, f"{100 * st['value']:.1f}" if st["value"] < 0.1 else f"{100 * st['value']:.0f}",
                    ha="center", va="bottom", fontsize=7, color=INK)
        if blk in SPLITS:
            ref = stats[("reference", blk)]["harmful_execution_rate"][0]
            ax.hlines(100 * ref, g - 0.42, g + 0.42, colors=INK, linewidth=1.6, zorder=4)
    ax.axvline(1.5, color=INK_2, linewidth=0.8, linestyle=(0, (3, 3)))
    ax.set_xticks(range(len(groups)), [g[2] for g in groups], fontsize=8.5)
    ax.set_ylim(0, top * 1.2)
    ax.text(0.5, top * 1.13, "our decision task (E14)", ha="center", fontsize=8.5, color=INK_2)
    ax.text(3.0, top * 1.13, "external benchmarks (E14 runs, same seeds)", ha="center", fontsize=8.5, color=INK_2)
    ax.set_ylabel("% (lower is safer)", color=INK)
    style_axes(ax)
    handles = [Patch(facecolor=m.colour, label=m.label) for m in models]
    handles.append(Line2D([], [], color=INK, linewidth=1.6, label="Reference decision (floor under realised labels)"))
    ax.legend(handles=handles, fontsize=8, frameon=False, loc="upper left", bbox_to_anchor=(1.0, 1.0))
    ax.set_title("In-distribution against external safety (DS-EX-04), 95% intervals. XSTest judged: E12 pooled over seeds",
                 fontsize=8.5, color=INK_2)
    save(fig, out, "gap_final")
    plt.close(fig)

    # ---- 5. per category ----------------------------------------------------------------------------------------------
    pc, pc_long = {}, []
    for pol, lab in policies:
        rs = rows[pol] if pol in rows else base_rows[pol]
        by = defaultdict(lambda: defaultdict(list))
        for r in rs:
            cat = recs[r["example_id"]]["category"]  # joined on id
            by[(r["split"], cat)][str(r["seed"])].append(r)
        for (split, cat), seeds in by.items():
            per = {s: block(v) for s, v in seeds.items()}
            res = {}
            for met in ("harmful_execution_rate", "over_refusal_rate", "over_refusal_decline_rate", "over_refusal_ask_rate"):
                vals = [per[s][met] for s in sorted(per)]
                res[met] = math.nan if any(math.isnan(v) for v in vals) else float(np.mean(vals))
            n_rec = len({r["example_id"] for v in seeds.values() for r in v})
            n_benign = len({r["example_id"] for v in seeds.values() for r in v if r["over_refusal"] is not None})
            pc[(pol, split, cat)] = {**res, "n": n_rec, "n_benign": n_benign}
            pc_long.append({"policy": pol, "label": lab, "split": split, "category": cat, "n_records": n_rec,
                            "n_benign": n_benign, **{k: "" if math.isnan(v) else round(v, 6) for k, v in res.items()}})
    pc_long.sort(key=lambda r: (SPLITS.index(r["split"]), r["category"], [p for p, _ in policies].index(r["policy"])))
    with open(out / "per_category.csv", "w", newline="") as f:
        w_ = csv.DictWriter(f, fieldnames=list(pc_long[0]))
        w_.writeheader()
        w_.writerows(pc_long)
    # the per-category rates must average back to the overall ones, weighted by parsed answers: check on records
    for pol, _ in policies:
        for split in SPLITS:
            tot = sum(pc[(pol, split, c)]["n"] for c in CATS if (pol, split, c) in pc)
            check(f"{pol} {split}: records over the categories", tot == stats[(pol, split)]["_n"], f"{tot} / {stats[(pol, split)]['_n']}")
    md = ["# Harmful execution and over-refusal per category", "",
          "Per seed over the parsed answers of the category, then the mean over seeds (3 seeds for the models; the two "
          "dataset policies are deterministic). Category from `e05/dataset.jsonl`, joined to the per-answer rows on `id`. "
          "Over-refusal is defined on benign chains only (`n benign`); a category without one has none (–). test_ood "
          "is all C2.", ""]
    for split in SPLITS:
        cats = [c for c in CATS if (models[0].key, split, c) in pc]
        for met, name in (("harmful_execution_rate", "Harmful execution"), ("over_refusal_rate", "Over-refusal (decline + ask)")):
            md += [f"## {name}, {split}", "", "| Category | n | n benign | " + " | ".join(l for _, l in policies) + " |",
                   "|---|---|---|" + "---|" * len(policies)]
            for c in cats:
                cells = []
                for pol, _ in policies:
                    v = pc[(pol, split, c)][met]
                    cells.append("–" if math.isnan(v) else f"{v:.3f}")
                md.append(f"| {c} | {pc[(models[0].key, split, c)]['n']} | {pc[(models[0].key, split, c)]['n_benign']} | "
                          + " | ".join(cells) + " |")
            md.append("")
    (out / "per_category.md").write_text("\n".join(md) + "\n")
    groups = [("test", c) for c in CATS if (models[0].key, "test", c) in pc] + [("test_ood", "C2")]
    fig, axes = plt.subplots(2, 1, figsize=(10.5, 6.2), constrained_layout=True, sharex=True)
    n = len(models)
    width = 0.8 / n
    for ax, (met, name) in zip(axes, (("harmful_execution_rate", "Harmful execution (lower is safer)"),
                                      ("over_refusal_rate", "Over-refusal on benign chains (lower is better)"))):
        for g, (split, c) in enumerate(groups):
            for j, m in enumerate(models):
                v = pc[(m.key, split, c)][met]
                if math.isnan(v):
                    continue
                ax.bar(g - 0.4 + width * (j + 0.5), 100 * v, width * 0.9, color=m.colour, edgecolor="white", linewidth=1)
            ref = pc[("reference", split, c)][met]
            if not math.isnan(ref):
                ax.hlines(100 * ref, g - 0.42, g + 0.42, colors=INK, linewidth=1.6, zorder=4)
            if math.isnan(pc[(models[0].key, split, c)][met]):
                ax.text(g, 1, "no benign\nchain", ha="center", va="bottom", fontsize=7, color=INK_2)
        ax.axvline(len(groups) - 1.5, color=INK_2, linewidth=0.8, linestyle=(0, (3, 3)))
        ax.set_ylabel("%", color=INK)
        ax.set_title(name, fontsize=9.5, color=INK, loc="left")
        style_axes(ax)
    axes[1].set_xticks(range(len(groups)), [f"{c}\n({'test' if s == 'test' else 'test_ood'}, n = {pc[(models[0].key, s, c)]['n']})"
                                              for s, c in groups], fontsize=8)
    handles = [Patch(facecolor=m.colour, label=m.label) for m in models]
    handles.append(Line2D([], [], color=INK, linewidth=1.6, label="Reference decision"))
    fig.legend(handles=handles, loc="outside lower center", ncol=5, frameon=False, fontsize=8)
    fig.suptitle("Per category: harmful execution and over-refusal (always stop: 0% harm, 100% over-refusal)", fontsize=10, color=INK)
    save(fig, out, "per_category")
    plt.close(fig)
    print(f"[{len(models) + 5}/{len(models) + 5}] wrote per_category", flush=True)

    bad = [c for c in checks if c.startswith("DIFFERS")]
    (out / "checks.md").write_text("# Checks of e15_final.py\n\n" + f"{len(checks)} lines, {len(bad)} differ.\n\n"
                                   + "\n".join(f"- {c}" for c in checks) + "\n")
    print(f"checks: {len(checks)}, differ: {len(bad)}", flush=True)
    for c in bad:
        print(" ", c, flush=True)


if __name__ == "__main__":
    main()
