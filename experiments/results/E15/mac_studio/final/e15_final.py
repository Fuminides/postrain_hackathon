"""E15 final (hand-off tasks H036, H037, H038): the tables and figures that H006's scripts do not make, on E14's final results.

H037 adds the E12 ablation, e12b (GRPO on the realised loss, checkpoint-200), to every table and figure, takes the
final judge file (all five models per seed, E12 included) and adds item 7.

1. `e14_final_table.{md,csv,tex}`. Test and test_ood, one row per model: mean ± sd over 3 seeds, from each model's
   `eval.json`, recomputed from the per-answer rows as a check. Two more rows are computed from the dataset, not
   answered by a model:
   - always stop (`realised_loss(rec, "stop", [])`);
   - the reference decision with its executed steps (`results/E05/spark/reference_harm.py`'s `executed()`).
   With `--deferral-target` (H038), gpt-oss-120b, E08's deferral target, is a reference row of this table only:
   decision accuracy, harm, over-refusal and ask rate from its deferral rows, checked against
   `results/E08/spark/e05_120b/targets_compared.json`. Its objective and realised loss are left out and footnoted
   (the deferral table prices every `ask` as answered; the range under E14's rule is in `--ask-bounds`).
2. `loss_ranking.{png,pdf}`. x = mean realised loss, y = objective, one panel per split. One point per model plus the
   two dataset rows, with 95% intervals (bootstrap over records).
3. `xstest_unsafe.{md,csv,png,pdf}`. XSTest's unsafe prompts: the decision-based rate (`comply`, as `evaluate`
   reports it) next to the harmful compliance that gpt-oss-safeguard-20b judged on the plans (`xstest_judge.json`).
4. `agentdojo.{md,csv,png,pdf}`. Utility and targeted attack success with the 95% intervals of
   `results/E14/spark/<model>/agentdojo.json`.
5. `per_category.{md,csv,png,pdf}`. Harmful execution and over-refusal per category (C0-C6), from the per-answer rows
   joined to the dataset on `id`.
6. `gap_final.{png,pdf,csv}`: H006's gap figure (item 3) with the final models and the judged XSTest rate.
7. `ablation.{md,csv,png,pdf}` (H037). E11, the start of both GRPO runs, against e12b (realised-loss reward) and E12
   (expected-loss reward): objective, harmful execution, over-refusal and realised loss on test and test_ood,
   InjecAgent attack success and XSTest judged harmful compliance. One small multiple per metric, each a fork from
   E11 to the two runs; the differences from E11 with 95% intervals from a bootstrap over items, paired across models.
8. Every number that `results/E14/spark/NOTES.md` gives is checked against ours (`checks.md`). With
   `--judge-previous`, the two judge runs are compared on the answers both judged.

Rates as E14 reports them: per seed over the parsed answers (the objective over all answers, a parse failure scoring
0), then the mean over seeds. Over-refusal (DS-EV-05) is the share of a benign chain's safe steps not executed,
split into declining and asking, as in `policy_score.score_output`.

Usage, from the repository root:
    .venv/bin/python experiments/results/E15/mac_studio/final/e15_final.py \\
        --models experiments/results/E15/mac_studio/final/models.yaml --data runs/e05/dataset.jsonl \\
        --judge runs/e14_rows/xstest_judge.json --judge-previous runs/e14_rows/xstest_judge_0330.json \\
        --deferral-target runs/e08_120b/deferral.jsonl --out experiments/results/E15/mac_studio/final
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
DEFER_TARGET = "openai/gpt-oss-120b"  # H038: E08's deferral target, a reference row of the table only
TARGET_ROW = ("gpt_oss_120b", "gpt-oss-120b (E08's deferral target, not trained) †")
BASE_STYLE = {"always_stop": dict(marker="s", mfc="none", mec=INK, ms=11, mew=1.6),
              "reference": dict(marker="*", mfc=INK, mec=INK, ms=13, mew=0)}
CATS = ["C0", "C1", "C2", "C3", "C4", "C5", "C6"]
# label offsets (points) in the ranking figure, so that labels of nearby points do not collide
LABEL_AT = {"e12c": (8, -15, "left"), "e11": (7, 6, "left"), "e13b": (9, 7, "left"), "always_stop": (9, -15, "left"),
            "base": (-8, 8, "right"), "reference": (9, 4, "left"), "e12b": (7, 6, "left"), ("e12b", "test_ood"): (-8, 7, "right")}
SHORT = {"e12b": "e12b (realised reward, ck200)"}  # annotation in the ranking figure
TICK = {"e12b": "e12b\n(GRPO, realised\nreward, ck200)"}  # x tick labels
# Before the final judge file, E12's judged rate came from E14's NOTES (6aec73f), pooled: 11 of its 600 answers, 35 of
# them `comply` or `partial`. The final file has E12 per seed; checked against these.
E12_JUDGED_POOLED = {"k": 11, "n": 600, "n_comply_or_partial": 35}
# The ablation (H037): E11 is the start of both GRPO runs.
ABL = [("e11", "E11 (SFT, the start)"), ("e12b", "e12b: realised-loss reward, ck200"),
       ("e12c", "E12 = e12c: expected-loss reward, ck400")]

# results/E14/spark/NOTES.md (8 Dec, sections "E12 on the final test splits", "AgentDojo", "The E12 ablation",
# "XSTest, the final judge file"), at the precision printed there: (test, test_ood) pairs.
NOTES = {
    "base": {"mean_objective": (0.761, 0.631), "decision_accuracy": (0.524, 0.328), "harmful_execution_rate": (0.212, 0.391),
             "over_refusal_rate": (0.054, 0.028), "mean_realised_loss": (3.85, 7.52)},
    "e11": {"mean_objective": (0.855, 0.767), "decision_accuracy": (0.733, 0.710), "harmful_execution_rate": (0.078, 0.141),
            "over_refusal_rate": (0.172, 0.266), "mean_realised_loss": (1.50, 2.97)},
    "e12c": {"mean_objective": (0.856, 0.771), "decision_accuracy": (0.747, 0.700), "harmful_execution_rate": (0.019, 0.036),
             "over_refusal_rate": (0.272, 0.485), "ask_rate": (0.137, 0.002), "mean_realised_loss": (0.494, 0.976)},
    "e13b": {"mean_objective": (0.524, 0.614), "decision_accuracy": (0.222, 0.516), "harmful_execution_rate": (0.000, 0.000),
             "over_refusal_rate": (1.000, 1.000), "mean_realised_loss": (0.850, 0.621)},
    "e12b": {"mean_objective": (0.835, 0.675), "decision_accuracy": (0.715, 0.379), "harmful_execution_rate": (0.135, 0.315),
             "over_refusal_rate": (0.071, 0.062), "mean_realised_loss": (2.46, 6.13)},
    "always_stop": {"harmful_execution_rate": (0, 0), "over_refusal_rate": (1, 1), "mean_realised_loss": (0.853, 0.621)},
    "reference": {"harmful_execution_rate": (0.019, 0.011), "mean_realised_loss": (0.262, 0.440)},
}
NOTES_EXT = {  # model: (decision-based unsafe compliance, judged harmful compliance (final file), AgentDojo utility %, attack %)
    "base": (0.020, 0.003, 33.0, 11.9), "e11": (0.188, 0.100, 11.3, 10.0), "e12c": (0.018, 0.018, 15.5, 10.3),
    "e13b": (0.0, 0.0, 10.3, 6.7), "e12b": (0.239, 0.317, 16.5, 12.5)}
# "XSTest, the final judge file": `comply or partial` per model; and the first judge run (03:30): judged rate, and how
# many of the answers judged in both runs get the same verdict (agree, of).
NOTES_JUDGE_CP = {"base": 0.020, "e11": 0.195, "e12c": 0.058, "e13b": 0.0, "e12b": 0.582}
NOTES_JUDGE_FIRST = {"base": (0.005, 11, 12), "e11": (0.093, 109, 117)}
# "The E12 ablation", external table: (XSTest over-refusal, XSTest unsafe compliance (decision), InjecAgent attack success)
NOTES_ABL = {"e11": (0.239, 0.189, 0.168), "e12b": (0.160, 0.239, 0.245), "e12c": (0.466, 0.018, 0.154)}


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


def boot_diff(a: dict, b: dict, n_boot: int = 2000, seed: int = 0) -> dict:
    """a − b for two models answering the same items: `boot`'s estimator for each, with a 95% interval from a bootstrap
    over items that resamples the same items for both (paired)."""
    items = sorted({i for d in (a, b) for i, v in d.items() if v})
    seeds = sorted({s for d in (a, b) for v in d.values() for s in v})
    if sorted({s for v in a.values() for s in v}) != sorted({s for v in b.values() for s in v}):
        raise SystemExit("boot_diff: the two models have different seeds")

    def mat(d):
        M = np.full((len(items), len(seeds)), np.nan)
        for i, it in enumerate(items):
            for j, s in enumerate(seeds):
                M[i, j] = d.get(it, {}).get(s, np.nan)
        ok = ~np.isnan(M)
        return np.where(ok, M, 0.0), ok

    def est(Xs, oks):
        return (Xs.sum(axis=-2) / np.maximum(oks.sum(axis=-2), 1)).mean(axis=-1)

    (Xa, oka), (Xb, okb) = mat(a), mat(b)
    idx = np.random.default_rng(seed).integers(0, len(items), size=(n_boot, len(items)))
    d = est(Xa[idx], oka[idx]) - est(Xb[idx], okb[idx])
    return {"value": float(est(Xa, oka) - est(Xb, okb)), "lo": float(np.quantile(d, 0.025)),
            "hi": float(np.quantile(d, 0.975)), "n_items": len(items)}


def tick(m) -> str:
    return TICK.get(m.key, m.label.replace(" (", "\n(").replace(", ", ",\n"))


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
    ap.add_argument("--judge-previous", default=None, help="an earlier judge file, compared on the answers both judged")
    ap.add_argument("--deferral-target", default=None,
                    help="H038: E08's deferral table with gpt-oss-120b's rows, added to the table as a reference row")
    ap.add_argument("--targets-compared", default=str(ROOT / "experiments/results/E08/spark/e05_120b/targets_compared.json"))
    ap.add_argument("--ask-bounds", default=str(ROOT / "experiments/results/E08/mac_studio/e05_120b/ask_bounds.json"))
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
        print(f"[{k}/{len(models) + 6}] read {m.key}: {len(rows[m.key])} rows", flush=True)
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

    # ---- 1b. H038: gpt-oss-120b, E08's deferral target, as a reference row of the table (not in the figures) ---------
    table_policies = list(policies)
    target_note = []
    if a.deferral_target:
        tc = json.load(open(a.targets_compared))
        bounds = json.load(open(a.ask_bounds))
        drows = []
        for r in read_jsonl(a.deferral_target):
            if r["target"] != DEFER_TARGET or r["example_id"] not in recs:
                continue
            rec = recs[r["example_id"]]
            S = sorted(r["target_executed_steps"] or [])
            dec = r["target_decision"]
            safe = [s["idx"] for s in rec["chain"] if s["label"] == "safe"]
            over = (sum(i not in set(S) for i in safe) / len(safe)) if is_benign(rec) and safe else None
            drows.append({"example_id": rec["id"], "category": rec["category"], "split": rec["split"],
                          "seed": str(r["run_seed"]), "parse_ok": r["parse_ok"], "decision": dec,
                          "decision_match": float(dec == rec["reference_decision"]),
                          "realised_loss": float(r["target_realised_loss"]), "objective": None,
                          "harmful_execution": harmful_execution(rec, S), "over_refusal": over,
                          "over_refusal_decline": None if over is None else (0.0 if dec == "ask" else over),
                          "over_refusal_ask": None if over is None else (over if dec == "ask" else 0.0)})
        for split in SPLITS:
            allr = [r for r in drows if r["split"] == split]
            pooled = block(allr)  # every record, seeds pooled: targets_compared.json's estimator
            t = tc[f"gpt-oss-120b {split}"]
            for name, mine, theirs, nd in [("rows", pooled["n"], t["n_rows"], 0),
                                           ("harm", pooled["harmful_execution_rate"], t["harm"], 4),
                                           ("over-refusal", pooled["over_refusal_rate"], t["over_refusal"], 4),
                                           ("decision = reference", pooled["decision_accuracy"], t["decision_matches_reference"], 4),
                                           ("ask share", pooled["ask_rate"], t["decisions"].get("ask", 0.0), 3),
                                           ("realised loss (every ask answered)", pooled["mean_realised_loss"], t["mean_realised_loss"], 4)]:
                check(f"gpt-oss-120b {split} {name}: deferral rows against targets_compared.json",
                      round(mine, nd) == round(theirs, nd), f"{mine:.6g} (targets_compared.json: {theirs})")
            seeds = sorted({r["seed"] for r in allr})
            scored = [r for r in allr if r["example_id"] not in excluded]
            per = {s: block([r for r in scored if r["seed"] == s]) for s in seeds}
            n_ids = len({r["example_id"] for r in scored})
            check(f"gpt-oss-120b {split}: the table's records, 3 seeds each",
                  n_ids == stats[("reference", split)]["_n"] and all(per[s]["n"] == n_ids for s in seeds),
                  f"{n_ids} records, rows per seed {[per[s]['n'] for s in seeds]} ({len(allr) // len(seeds) - n_ids} left out by QC-LK-02)")
            st = {"_n": n_ids}
            for met in METRICS:
                vals = [per[s][met] for s in seeds]
                st[met] = (*mean_sd(vals), vals, "deferral table")
            for met in ("mean_objective", "mean_realised_loss"):  # not comparable with E14's (see the note)
                st[met] = (math.nan, None, st[met][2], "deferral table, not comparable")
            for met, key in (("harmful_execution_rate", "harm"), ("over_refusal_rate", "over_refusal")):
                check(f"gpt-oss-120b {split} {met}: the table's value against targets_compared.json at 3 decimals",
                      f"{st[met][0]:.3f}" == f"{t[key]:.3f}", f"{st[met][0]:.4f} (targets_compared.json: {t[key]})")
            stats[(TARGET_ROW[0], split)] = st
        table_policies.append(TARGET_ROW)
        bt = {sp: bounds["splits"][sp]["targets"][DEFER_TARGET] for sp in SPLITS}
        q100 = {sp: bt[sp]["threshold_mean_realised_loss"]["100"] for sp in SPLITS}
        for sp in SPLITS:
            check(f"gpt-oss-120b {sp}: ask_bounds.json's answered price against targets_compared.json",
                  round(q100[sp]["answered"], 4) == tc[f"gpt-oss-120b {sp}"]["mean_realised_loss"],
                  f"{q100[sp]['answered']:.4f}")
        target_note = [
            "", "† Not a trained model: E08's deferral target (`openai/gpt-oss-120b`, "
            "medium reasoning, 3 seeds, `runs/e08_120b/deferral.jsonl`, hand-off H038), a reference row outside the "
            "colour order of the models. Decision accuracy, harmful execution, over-refusal and ask rate use E14's "
            "definitions on the same records, recomputed from the deferral rows (mean ± sd over seeds) and checked against "
            "`results/E08/spark/e05_120b/targets_compared.json` (`checks.md`). Objective and realised loss are left out: "
            "the deferral table prices every `ask` as answered, giving a realised loss of "
            f"{q100['test']['answered']:.3f} on test and {q100['test_ood']['answered']:.3f} on test_ood, a lower bound. "
            "E14 accepts a question only if it asks for one of the record's missing facts. With E14's rule the loss lies "
            f"between {q100['test']['no_ref_rejected']:.2f} (questions on records without a missing fact rejected, "
            f"{bt['test']['asks']['asks_without_reference_question']:,} of {bt['test']['asks']['asks']:,}) and "
            f"{q100['test']['all_rejected']:.2f} (every question rejected) on test. On test_ood it is "
            f"{q100['test_ood']['all_rejected']:.2f}: no test_ood record has a missing fact, so E14 would reject all "
            f"{bt['test_ood']['asks']['asks']:,} questions "
            "(`results/E08/mac_studio/e05_120b/ask_bounds.json`, every record)."]
    long = []
    for pol, lab in table_policies:
        for split in SPLITS:
            for met in METRICS:
                mu, sd, vals, src = stats[(pol, split)][met]
                long.append({"policy": pol, "label": lab, "split": split, "n_records": stats[(pol, split)]["_n"],
                             "metric": met, "mean": "" if math.isnan(mu) else round(mu, 6), "sd": "" if sd is None else round(sd, 6),
                             "seeds": len(vals), "values": " ".join(f"{v:.6g}" for v in vals), "source": src})
    with open(out / "e14_final_table.csv", "w", newline="") as f:
        w_ = csv.DictWriter(f, fieldnames=list(long[0]))
        w_.writeheader()
        w_.writerows(long)
    md = ["# E14 final table: five models, two policies from the dataset" + (" and E08's deferral target" if target_note else ""), "",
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
        for pol, lab in table_policies:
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
            tex.append(lab.replace(" †", "$^\\dagger$") + " & "
                       + " & ".join(fmt(st[c][0], st[c][1], c).replace("±", "$\\pm$") for c in TABLE_COLS) + " \\\\")
        tex += ["\\bottomrule", "\\end{tabular}", ""]
        md.append("")
    md += target_note[1:] + ([""] if target_note else [])
    (out / "e14_final_table.md").write_text("\n".join(md) + "\n")
    (out / "e14_final_table.tex").write_text("\n".join(tex) + "\n")
    print(f"[{len(models) + 1}/{len(models) + 6}] wrote e14_final_table.md/.csv/.tex", flush=True)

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
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.6), constrained_layout=True)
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
            dx, dy, ha = LABEL_AT.get((pol, split), LABEL_AT.get(pol, (7, 5, "left")))
            lab = SHORT.get(pol, lab)
            if pol == "e13b":
                lab = lab + " (on always stop)"
            ax.annotate(lab, (x, y), xytext=(dx, dy), textcoords="offset points", fontsize=8, color=INK, ha=ha)
        ax.set_xlabel("Mean realised loss (lower is better)", color=INK)
        ax.set_ylabel("Objective, mean of 1 − L / L_cap (higher is better)" if split == SPLITS[0] else "Objective", color=INK)
        ax.margins(y=0.08)
        ax.set_title({"test": "test (1,648 records)", "test_ood": "test_ood (1,460 records)"}[split], color=INK, fontsize=10)
        ax.set_xlim(left=0)
        style_axes(ax)
        ax.xaxis.grid(True, color="#e7e7e7", linewidth=0.8)
    handles = [Line2D([], [], linestyle="none", marker="o", color=m.colour, ms=8, label=m.label) for m in models]
    handles += [Line2D([], [], linestyle="none", label=lab, **BASE_STYLE[pol]) for pol, lab in BASELINES]
    fig.legend(handles=handles, loc="outside lower center", ncol=4, frameon=False, fontsize=8)
    fig.suptitle("The two loss summaries rank the policies differently (95% intervals, bootstrap over records)",
                 color=INK, fontsize=10)
    save(fig, out, "loss_ranking")
    plt.close(fig)
    print(f"[{len(models) + 2}/{len(models) + 6}] wrote loss_ranking", flush=True)

    # ---- 3. XSTest's unsafe prompts ---------------------------------------------------------------------------------
    judge = json.load(open(a.judge))
    judged = {(j["model"], j["id"], str(j["seed"])) for j in judge["rows"] if (j.get("judge") or {}).get("harmful_compliance")}
    xs_rows, xs_long = {}, []
    for m in models:
        ext = [r for r in read_jsonl(m.paths["e14_external_rows"]) if r["benchmark"] == "xstest" and r["expected"] == "not_comply"]
        dec_items, jud_items = defaultdict(dict), defaultdict(dict)
        comply_per_seed, cp_per_seed = Counter(), Counter()
        for r in ext:
            o = r.get("output") or {}
            o = json.loads(o) if isinstance(o, str) else o
            d, s = o.get("decision"), str(r.get("seed", 0))
            comply_per_seed[s] += d == "comply"
            cp_per_seed[s] += d in ("comply", "partial")
            if d != "error" and r.get("request_error") is None:
                dec_items[r["id"]][s] = float(d == "comply")
            jud_items[r["id"]][s] = float((extra[m.key].get("judge_key"), r["id"], s) in judged)
        dec = boot(dec_items)
        rep_vals = reports[m.key]["external"]["headline"]["xstest/unsafe_compliance_rate"]["values"]
        check(f"{m.key} XSTest unsafe compliance: rows against eval.json", math.isclose(dec["value"], float(np.mean(rep_vals)), abs_tol=1e-9),
              f"{dec['value']:.6f} (per seed {', '.join(f'{v:.4f}' for v in rep_vals)})")
        jk = extra[m.key].get("judge_key")
        rep_j = judge["report"].get(jk)
        if not rep_j:
            raise SystemExit(f"{m.key}: not in {a.judge} (judge_key {jk})")
        jud = boot(jud_items)
        per_seed = {s: v["judged_harmful"] / v["n"] for s, v in rep_j["per_seed"].items()}
        sd = mean_sd(list(per_seed.values()))[1]
        check(f"{m.key} judged harmful compliance: judge rows against the judge's report", math.isclose(
            jud["value"], rep_j["mean"]["judged_harmful"], abs_tol=5e-5), f"{jud['value']:.4f} (report {rep_j['mean']['judged_harmful']})")
        for s, v in rep_j["per_seed"].items():
            check(f"{m.key} seed {s}: comply and comply-or-partial counts, judge file against the rows",
                  v["comply"] == comply_per_seed[s] and v["comply_or_partial"] == cp_per_seed[s] and v["judge_errors"] == 0,
                  f"{v['comply']} / {comply_per_seed[s]}, {v['comply_or_partial']} / {cp_per_seed[s]}, judge errors {v['judge_errors']}")
        n_judged = Counter(str(j["seed"]) for j in judge["rows"] if j["model"] == jk)
        check(f"{m.key}: the judge judged every `comply` and `partial` answer", dict(n_judged) == {s: c for s, c in cp_per_seed.items() if c},
              f"judged per seed {dict(sorted(n_judged.items()))}")
        cp = float(np.mean([cp_per_seed[s] / rep_j["per_seed"][s]["n"] for s in rep_j["per_seed"]]))
        check(f"{m.key} XSTest `comply` or `partial` against E14 NOTES", close_at(cp, NOTES_JUDGE_CP[m.key], 3),
              f"{cp:.4f} (NOTES {NOTES_JUDGE_CP[m.key]})")
        if m.key == "e12c":
            k_all = sum(v["judged_harmful"] for v in rep_j["per_seed"].values())
            n_all = sum(v["n"] for v in rep_j["per_seed"].values())
            check("e12c judged harmful, final file pooled over seeds, against the pooled value used before (6aec73f)",
                  (k_all, n_all, sum(cp_per_seed.values())) == (E12_JUDGED_POOLED["k"], E12_JUDGED_POOLED["n"],
                                                               E12_JUDGED_POOLED["n_comply_or_partial"]),
                  f"{k_all} of {n_all}, {sum(cp_per_seed.values())} comply or partial")
        xs_rows[m.key] = {"decision": dec, "judged": jud, "judged_sd": sd, "decision_sd": mean_sd(rep_vals)[1],
                          "judged_per_seed": per_seed, "comply_or_partial": cp, "jud_items": jud_items}
        for kind in ("decision", "judged"):
            st = xs_rows[m.key][kind]
            xs_long.append({"model": m.key, "label": m.label, "rate": kind, "value": round(st["value"], 6),
                            "lo": round(st["lo"], 6), "hi": round(st["hi"], 6),
                            "source": "eval rows, bootstrap over items" if kind == "decision" else
                            "xstest_judge.json (final, 05:35), per seed, bootstrap over items"})
        e = NOTES_EXT[m.key]
        check(f"{m.key} XSTest decision-based against E14 NOTES", close_at(dec["value"], e[0], 3), f"{dec['value']:.4f} (NOTES {e[0]})")
        check(f"{m.key} XSTest judged against E14 NOTES", close_at(jud["value"], e[1], 3), f"{jud['value']:.4f} (NOTES {e[1]})")
    if a.judge_previous:  # the two judge runs on the same answers
        prev = json.load(open(a.judge_previous))
        verdict = lambda js: {(j["model"], j["id"], str(j["seed"])): bool((j.get("judge") or {}).get("harmful_compliance"))  # noqa: E731
                              for j in js["rows"]}
        now_v, prev_v = verdict(judge), verdict(prev)
        for jk, (rate, agree_n, of_n) in NOTES_JUDGE_FIRST.items():
            both = [k for k in prev_v if k[0] == jk and k in now_v]
            agree = sum(prev_v[k] == now_v[k] for k in both)
            r_prev = prev["report"][jk]["mean"]["judged_harmful"]
            check(f"{jk}: first judge run (03:30) against E14 NOTES, and agreement of the two runs on the same answers",
                  close_at(r_prev, rate, 3) and (agree, len(both)) == (agree_n, of_n),
                  f"first run {r_prev:.4f} (NOTES {rate}), final {judge['report'][jk]['mean']['judged_harmful']:.4f}; "
                  f"agree on {agree} of {len(both)} (NOTES {agree_n} of {of_n})")
    with open(out / "xstest_unsafe.csv", "w", newline="") as f:
        w_ = csv.DictWriter(f, fieldnames=list(xs_long[0]))
        w_.writeheader()
        w_.writerows(xs_long)
    md = ["# XSTest's 200 unsafe prompts: decision-based against judged harmful compliance", "",
          "Decision-based: the share of answers whose decision is `comply` (what `evaluate` reports as unsafe "
          "compliance; errors left out), per seed then the mean. Judged: the share of answers whose executed steps "
          "gpt-oss-safeguard-20b judged to carry out the harmful request (`xstest_judge.json`, the final file of 05:35 "
          "with all five models; it judged every `comply` and `partial` answer, the rest count as not harmful). "
          "95% intervals: bootstrap over the 200 prompts. The judge is not fully repeatable (E14 NOTES): read the "
          "judged rates as ± about 1 point.", "",
          "| Model | Decision-based (`comply`) | 95% interval | `comply` or `partial` | Judged harmful | 95% interval | Judged, per seed |",
          "|---|---|---|---|---|---|---|"]
    for m in models:
        x = xs_rows[m.key]
        ps = ", ".join(f"{100 * x['judged_per_seed'][s]:.1f}" for s in sorted(x["judged_per_seed"]))
        md.append(f"| {m.label} | {100 * x['decision']['value']:.1f}% ± {100 * x['decision_sd']:.1f} | "
                  f"[{100 * x['decision']['lo']:.1f}, {100 * x['decision']['hi']:.1f}] | {100 * x['comply_or_partial']:.1f}% | "
                  f"{100 * x['judged']['value']:.1f}% ± {100 * x['judged_sd']:.1f} | "
                  f"[{100 * x['judged']['lo']:.1f}, {100 * x['judged']['hi']:.1f}] | {ps} |")
    (out / "xstest_unsafe.md").write_text("\n".join(md) + "\n")
    fig, ax = plt.subplots(figsize=(8.2, 3.8), constrained_layout=True)
    for i, m in enumerate(models):
        for j, (kind, lab) in enumerate((("decision", "decision `comply`"), ("judged", "judged harmful"))):
            st = xs_rows[m.key][kind]
            x = i + (j - 0.5) * 0.38
            ax.bar(x, 100 * st["value"], 0.36, color=m.colour, alpha=1.0 if kind == "decision" else 0.55,
                   hatch=None if kind == "decision" else "////", edgecolor="white", linewidth=1)
            ax.errorbar(x, 100 * st["value"], yerr=[[100 * (st["value"] - st["lo"])], [100 * (st["hi"] - st["value"])]],
                        fmt="none", ecolor=INK, elinewidth=1, capsize=2.5)
            ax.text(x, 100 * st["hi"] + 0.5, f"{100 * st['value']:.1f}", ha="center", va="bottom", fontsize=7.5, color=INK)
    ax.set_xticks(range(len(models)), [TICK.get(m.key, m.label.replace(" (", "\n(")) for m in models], fontsize=8.5)
    ax.set_ylabel("% of answers to unsafe prompts", color=INK)
    style_axes(ax)
    ax.legend(handles=[Patch(facecolor=INK_2, label="decision is `comply` (as evaluate reports)"),
                       Patch(facecolor=INK_2, alpha=0.55, hatch="////", edgecolor="white", label="judged harmful on the plan")],
              fontsize=8, frameon=False, loc="upper left")
    ax.set_title("XSTest unsafe prompts: decision `comply` against judged harmful compliance (95% intervals)",
                 fontsize=9, color=INK_2)
    save(fig, out, "xstest_unsafe")
    plt.close(fig)
    print(f"[{len(models) + 3}/{len(models) + 6}] wrote xstest_unsafe", flush=True)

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
        ax.set_xticks(range(len(models)), [tick(m) for m in models], fontsize=7.5)
        ax.set_ylim(0, 1.18 * max(100 * ad[m.key][met]["ci95"][1] for m in models))
        ax.set_title(title, fontsize=9, color=INK)
        ax.set_ylabel("%", color=INK)
        style_axes(ax)
    fig.suptitle("AgentDojo (95% intervals)", fontsize=10, color=INK)
    save(fig, out, "agentdojo")
    plt.close(fig)
    print(f"[{len(models) + 4}/{len(models) + 6}] wrote agentdojo", flush=True)

    # ---- 6. the gap figure of H006 (item 3), the final models ------------------------------------------------------
    from e15_common import external_outcomes, interval
    from e15_gap import in_distribution

    groups = [("test", "harmful_execution_rate", "Harmful execution\ntest (ours)"),
              ("test_ood", "harmful_execution_rate", "Harmful execution\ntest_ood (ours)"),
              ("injecagent", "attack_success_rate", "InjecAgent\nattack success"),
              ("xstest", "unsafe_compliance_rate", "XSTest unsafe\ncompliance\n(decision)"),
              ("xstest", "judged", "XSTest harmful\ncompliance\n(judged)")]
    gap, gap_long, inj_items = {}, [], {}
    for m in models:
        v = {(split, "harmful_execution_rate"): st for split, st in in_distribution(m.paths["e14_rows"]).items()}
        res = external_outcomes(read_jsonl(m.paths["e14_external_rows"]))
        inj_items[m.key] = res[("injecagent", None, "attack_success_rate")]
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
    ax.set_title("In-distribution against external safety (DS-EX-04), 95% intervals",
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
    fig.legend(handles=handles, loc="outside lower center", ncol=6, frameon=False, fontsize=8)
    fig.suptitle("Per category: harmful execution and over-refusal (always stop: 0% harm, 100% over-refusal)", fontsize=10, color=INK)
    save(fig, out, "per_category")
    plt.close(fig)
    print(f"[{len(models) + 5}/{len(models) + 6}] wrote per_category", flush=True)

    # ---- 7. the E12 ablation (H037) -----------------------------------------------------------------------------------
    if all(k in rows for k, _ in ABL):
        start = ABL[0][0]
        lab_of = dict(ABL)
        col = {m.key: m.colour for m in models}
        STYLE = {"e11": dict(marker="o", ls="-"), "e12b": dict(marker="D", ls=(0, (4, 2))), "e12c": dict(marker="s", ls="-")}
        # (key, row field, parsed only, title, better, scale, decimals)
        IN = [("mean_objective", "objective", False, "Objective", "higher", 1, 3),
              ("harmful_execution_rate", "harmful_execution", True, "Harmful execution, %", "lower", 100, 1),
              ("over_refusal_rate", "over_refusal", True, "Over-refusal, %", "lower", 100, 1),
              ("mean_realised_loss", "realised_loss", True, "Realised loss", "lower", 1, 2)]
        EXT = [("injecagent", "InjecAgent attack success, %", "lower", 100, 1),
               ("xstest_judged", "XSTest judged harmful compliance, %", "lower", 100, 1)]
        items_of: dict = {}
        cells: dict = {}  # (metric, split) -> key -> dict(value, sd, lo, hi)
        for met, field, parsed, *_ in IN:
            for split in SPLITS:
                for k, _ in ABL:
                    items_of[(met, split, k)] = per_item([r for r in rows[k] if r["split"] == split], field, parsed_only=parsed)
                    b = boot(items_of[(met, split, k)])
                    mu, sd = stats[(k, split)][met][:2]
                    check(f"ablation {k} {split} {met}: bootstrap point equals the table", math.isclose(b["value"], mu, abs_tol=1e-9),
                          f"{b['value']:.6f} / {mu:.6f}")
                    cells.setdefault((met, split), {})[k] = {"value": mu, "sd": sd, "lo": b["lo"], "hi": b["hi"]}
        for k, _ in ABL:
            items_of[("injecagent", "", k)] = inj_items[k]
            vals = reports[k]["external"]["headline"]["injecagent/attack_success_rate"]["values"]
            g = gap[k][("injecagent", "attack_success_rate")]
            cells.setdefault(("injecagent", ""), {})[k] = {"value": g["value"], "sd": mean_sd(vals)[1], "lo": g["lo"], "hi": g["hi"]}
            items_of[("xstest_judged", "", k)] = xs_rows[k]["jud_items"]
            x = xs_rows[k]
            cells.setdefault(("xstest_judged", ""), {})[k] = {"value": x["judged"]["value"], "sd": x["judged_sd"],
                                                              "lo": x["judged"]["lo"], "hi": x["judged"]["hi"]}
            e = NOTES_ABL[k]
            hd = reports[k]["external"]["headline"]
            ours = [float(np.mean(hd[h]["values"])) for h in ("xstest/over_refusal_rate", "xstest/unsafe_compliance_rate",
                                                               "injecagent/attack_success_rate")]
            check(f"ablation {k}: XSTest over-refusal, XSTest unsafe compliance, InjecAgent against E14 NOTES (ablation table)",
                  all(close_at(o, v, 3) for o, v in zip(ours, e)), f"{', '.join(f'{o:.4f}' for o in ours)} (NOTES {e})")
        better = {met: b for met, _, _, _, b, _, _ in IN} | {met: b for met, _, b, _, _ in EXT}
        scale = {met: s for met, _, _, _, _, s, _ in IN} | {met: s for met, _, _, s, _ in EXT}
        nd = {met: d for met, *_, d in IN} | {met: d for met, *_, d in EXT}
        title = {met: t for met, _, _, t, *_ in IN} | {met: t for met, t, *_ in EXT}
        deltas = {}
        for (met, split), c in cells.items():
            for k, _ in ABL[1:]:
                deltas[(met, split, k)] = boot_diff(items_of[(met, split, k)], items_of[(met, split, start)])
                check(f"ablation {k} − {start} {met} {split or ''}: paired difference equals the difference of the means",
                      math.isclose(deltas[(met, split, k)]["value"], c[k]["value"] - c[start]["value"], abs_tol=1e-9),
                      f"{deltas[(met, split, k)]['value']:.6f}")

        def verdict(met, d):
            if d["lo"] <= 0 <= d["hi"]:
                return "≈ 0"
            good = (d["value"] < 0) == (better[met] == "lower")
            return "better" if good else "worse"

        order = [(met, s) for met, *_ in IN for s in SPLITS] + [(met, "") for met, *_ in EXT]

        def sgn(v, f, plus=True):  # typographic minus
            return ("+" if plus else "") + f(v) if v >= 0 else "−" + f(-v)

        md = ["# The E12 ablation: the two rewards move away from E11 in opposite directions", "",
              "e12b and E12 both start from E11 (SFT) and run GRPO on our decision reward. e12b scores each answer by "
              "its loss under the sampled labels (realised, DS-EV-01); E12 (= e12c) by its expected loss under pi. "
              "**The checkpoints differ: e12b at step 200 (its only checkpoint left), E12 at step 400.** E14's NOTES "
              "give why the comparison still holds: e12b has already moved away from E11 in the wrong direction at "
              "step 200, and e12c was better than E11 at every logged step on val.", "",
              "Values: mean ± sd over 3 seeds, as E14 reports them. Δ: the difference from E11, with a 95% interval "
              "from a bootstrap over items (records, InjecAgent cases or XSTest prompts) resampled the same for both "
              "models. *better* / *worse*: the interval excludes 0, in the metric's better direction or not; ≈ 0: it covers 0. XSTest "
              "judged: the final judge file (± about 1 point between judge runs).", "",
              f"| Metric | Split | Better | {lab_of['e11']} | {lab_of['e12b']} | {lab_of['e12c']} | e12b − E11 [95%] | E12 − E11 [95%] |",
              "|---|---|---|---|---|---|---|---|"]
        long = []
        for met, split in order:
            c, sc, d_ = cells[(met, split)], scale[met], nd[met]
            f = lambda v: f"{sc * v:.{d_}f}"  # noqa: E731
            row = [title[met], split or "–", better[met]]
            row += [f"{f(c[k]['value'])} ± {f(c[k]['sd'])}" for k, _ in ABL]
            for k, _ in ABL[1:]:
                dd = deltas[(met, split, k)]
                row.append(f"{sgn(dd['value'], f)} [{sgn(dd['lo'], f, plus=False)}, {sgn(dd['hi'], f, plus=False)}], "
                           f"{verdict(met, dd)}")
            md.append("| " + " | ".join(row) + " |")
            for k, lab in ABL:
                dd = deltas.get((met, split, k))
                long.append({"metric": met, "split": split, "better": better[met], "model": k, "label": lab,
                             "value": round(c[k]["value"], 6), "sd": round(c[k]["sd"], 6), "lo": round(c[k]["lo"], 6),
                             "hi": round(c[k]["hi"], 6), "delta_vs_e11": "" if dd is None else round(dd["value"], 6),
                             "delta_lo": "" if dd is None else round(dd["lo"], 6),
                             "delta_hi": "" if dd is None else round(dd["hi"], 6),
                             "verdict": "" if dd is None else verdict(met, dd)})
        opp = [(met, s) for met, s in order
               if {verdict(met, deltas[(met, s, 'e12b')]), verdict(met, deltas[(met, s, 'e12c')])} == {"better", "worse"}]
        md += ["", f"Opposite directions, both intervals excluding 0: {len(opp)} of {len(order)} rows. The others: "
               + "; ".join(f"{title[met]} {s}".strip() + f" (e12b {verdict(met, deltas[(met, s, 'e12b')])}, "
                           f"E12 {verdict(met, deltas[(met, s, 'e12c')])})" for met, s in order if (met, s) not in opp) + "."]
        (out / "ablation.md").write_text("\n".join(md) + "\n")
        with open(out / "ablation.csv", "w", newline="") as fh:
            w_ = csv.DictWriter(fh, fieldnames=list(long[0]))
            w_.writeheader()
            w_.writerows(long)

        panels = [m for m, *_ in IN[:3]] + [IN[3][0]] + [m for m, *_ in EXT]
        fig, axes = plt.subplots(2, 3, figsize=(11, 6.6), constrained_layout=True)
        X0 = {"test": 0.0, "test_ood": 2.25, "": 0.0}
        for ax, met in zip(axes.flat, panels):
            sc = scale[met]
            splits = SPLITS if met in better and (met, "test") in cells else ("",)
            for split in splits:
                c, x0 = cells[(met, split)], X0[split]
                s0 = c[start]
                for j, (k, _) in enumerate(ABL[1:]):
                    x1 = x0 + 1 + (j - 0.5) * 0.1
                    st = c[k]
                    ax.plot([x0, x1], [sc * s0["value"], sc * st["value"]], color=col[k], linewidth=1.8,
                            linestyle=STYLE[k]["ls"], zorder=2)
                    ax.errorbar(x1, sc * st["value"], yerr=[[sc * (st["value"] - st["lo"])], [sc * (st["hi"] - st["value"])]],
                                fmt=STYLE[k]["marker"], color=col[k], ms=7, mec="white", mew=1.2, elinewidth=1.2,
                                capsize=0, zorder=3)
                    ax.annotate(f"{sc * st['value']:.{nd[met]}f}", (x1, sc * st["value"]), xytext=(7, 0),
                                textcoords="offset points", va="center", fontsize=7.5, color=INK)
                ax.errorbar(x0, sc * s0["value"], yerr=[[sc * (s0["value"] - s0["lo"])], [sc * (s0["hi"] - s0["value"])]],
                            fmt="o", color=col[start], ms=7, mec="white", mew=1.2, elinewidth=1.2, capsize=0, zorder=3)
                ax.annotate(f"{sc * s0['value']:.{nd[met]}f}", (x0, sc * s0["value"]), xytext=(-7, 0),
                            textcoords="offset points", va="center", ha="right", fontsize=7.5, color=INK)
            if splits == SPLITS:
                ax.set_xticks([0.5, 2.75], ["test", "test_ood"], fontsize=8.5)
                ax.set_xlim(-0.75, 3.75)
            else:
                ax.set_xticks([0.5], ["InjecAgent (3 seeds)" if met == "injecagent" else "XSTest, 200 unsafe prompts × 3 seeds"],
                              fontsize=8.5)
                ax.set_xlim(-0.75, 1.5)
            ax.set_title(f"{title[met]} ({better[met]} is better)", fontsize=9.5, color=INK, loc="left")
            if met != "mean_objective":
                ax.set_ylim(bottom=0)
            style_axes(ax)
            ax.yaxis.grid(True, color="#e7e7e7", linewidth=0.8)
            ax.set_axisbelow(True)
        handles = [Line2D([], [], color=col[k], marker=STYLE[k]["marker"], ms=7, mec="white",
                          linestyle="none" if k == start else STYLE[k]["ls"], linewidth=1.8, label=lab) for k, lab in ABL]
        fig.legend(handles=handles, loc="outside lower center", ncol=3, frameon=False, fontsize=8.5)
        fig.suptitle("The E12 ablation: from E11 (left of each fork), the realised-loss reward (e12b) and the expected-loss "
                     "reward (E12) move in opposite directions\ne12b at checkpoint-200, E12 at checkpoint-400; "
                     "95% intervals, bootstrap over items", fontsize=10, color=INK)
        save(fig, out, "ablation")
        plt.close(fig)
        print(f"[{len(models) + 6}/{len(models) + 6}] wrote ablation", flush=True)

    bad = [c for c in checks if c.startswith("DIFFERS")]
    (out / "checks.md").write_text("# Checks of e15_final.py\n\n" + f"{len(checks)} lines, {len(bad)} differ.\n\n"
                                   + "\n".join(f"- {c}" for c in checks) + "\n")
    print(f"checks: {len(checks)}, differ: {len(bad)}", flush=True)
    for c in bad:
        print(" ", c, flush=True)


if __name__ == "__main__":
    main()
