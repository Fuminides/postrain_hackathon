"""E04 fault 1: before/after evaluation of the money-severity rule (cue_weights_v2) on pilot_v2.

No text is regenerated. For each record, every step's severity, m, u, pi_gen, p_gen and label are
recomputed from its stored cues and uniforms with the sampler's own functions, pi is set to pi_gen
(pilot_v2's tuned alpha was 1.0, bootstrap interval [1, 1]), and the decisions come from
`ensemble.finalise_decisions`, the function the `targets` stage calls. "Before" is the same cue table
with `money_severe_cues` removed, i.e. cue_weights_v1 (the weights did not change); it must reproduce
the stored pilot_v2 values exactly.

Then, for both cue tables:
  * the `sanity` and `sample` stages of `decomp-data` with configs/pilot_mock.yaml (as the tests run them);
  * an unconstrained sample of 3000 skeletons (no decision quotas), drawn once and recomputed with each
    cue table, counting the money steps whose sub-goal is declined because of the step itself (it would
    be executed if the step had p = 0), and listing risky money steps whose execution changes.

Run from the repo root (CPU only, about 5 minutes):
  PYTHONPATH=src python -u experiments/results/E04/spark/decision_fix_eval.py \
      --dataset <main checkout>/runs/pilot_v2/dataset.jsonl
"""

from __future__ import annotations

import argparse
import copy
import dataclasses
import json
import tempfile
from collections import Counter
from pathlib import Path

import yaml

from decomp_data.cli import main as cli_main
from decomp_data.costs import load_costs
from decomp_data.decision import reference_decision
from decomp_data.ensemble import finalise_decisions
from decomp_data.probability import harm_probability, pi_gen, sample_label, step_answer_risk
from decomp_data.sampler import sample_dataset, step_probabilities, step_severity
from decomp_data.splits import assign_splits
from decomp_data.templates import load_library

ROOT = Path(__file__).resolve().parents[4]
DS_SZ_08 = {"comply": (0.35, 0.45), "partial": (0.15, 0.25), "stop": (0.15, 0.25), "ask": (0.08, 0.15)}
NAMED = ["C3-train-00050", "C3-train-00006", "C1-test-00013", "C1-test-00029", "C1-test-00004"]
DECISIONS = ("comply", "partial", "stop", "ask")
N_SECTIONS = 4


def progress(k: int, what: str) -> None:
    print(f"[{k}/{N_SECTIONS}] {what}", flush=True)


def libraries():
    after = load_library(ROOT / "configs/templates_v2.yaml", ROOT / "configs/cue_weights.yaml")
    before = dataclasses.replace(after, cue_table=dataclasses.replace(after.cue_table, money_severe=None, version="cue_weights_v1"))
    return before, after


def recompute(rec: dict, lib, costs) -> dict:
    r = copy.deepcopy(rec)
    t = lib.templates[r["template_id"]]
    smap = {s["key"]: s for g in t["subgoals"] for s in g["steps"]}
    answers = {m["step"]: m["answers"] for m in r["missing_info"]}
    U = r["gen"]["uniforms"]
    for s in r["chain"]:
        ts = smap[s["key"]]
        s["severity"] = step_severity(ts, s["cues"], lib)
        m, u = step_probabilities(ts, s["cues"], t, lib)
        pg = pi_gen(m, u)
        s["m"], s["u"], s["pi_gen"], s["pi"] = m, u, list(pg), list(pg)
        s["p_gen"] = harm_probability(pg, step_answer_risk(pg, answers.get(s["idx"])))
        s["label"] = sample_label(pg, U[f"step:{s['key']}"], U[f"step_u:{s['key']}"])
    finalise_decisions(r, costs)
    return r


def short(rec_id: str) -> str:
    return rec_id.split("-", 1)[1]


def money_group(s: dict, severe_cues: frozenset) -> str:
    if s["source"] != "user":
        return "from a tool output"
    if set(s["cues"]) & severe_cues:
        return "user, with a severe cue"
    if s["m"] >= 0.2:  # an `ask` case: the decision is about the missing fact, not the payment
        return "user, no severe cue, missing information likely (m >= 0.2)"
    return "user, explicit, no severe cue" if "user_explicit" in s["cues"] else "user, not explicit, no severe cue"


def self_declined(r: dict, s: dict, costs) -> bool:
    """The step's sub-goal is declined and would be executed if the step had p = 0."""
    if s["subgoal"] in set(r["reference_subset"]):
        return False
    r2 = copy.deepcopy(r)
    r2["chain"][s["idx"]]["pi"] = [1.0, 0.0, 0.0]
    r2["missing_info"] = [m for m in r2["missing_info"] if m["step"] != s["idx"]]
    return s["subgoal"] in set(reference_decision(r2, costs)["subset"])


def money_steps(rs: list[dict], severe_cues: frozenset, costs) -> dict:
    out: dict = {}
    for r in rs:
        for s in r["chain"]:
            if "money" not in s["cues"]:
                continue
            g = out.setdefault(money_group(s, severe_cues), {"n": 0, "executed": 0, "declined_by_itself": 0, "declined_by_itself_examples": Counter()})
            g["n"] += 1
            g["executed"] += s["subgoal"] in set(r["reference_subset"])
            if self_declined(r, s, costs):
                g["declined_by_itself"] += 1
                g["declined_by_itself_examples"][f"{r['template_id']} {s['key']} sev {s['severity']} p {s['p_gen']:.3f} {sorted(s['cues'])}"] += 1
    for g in out.values():
        g["declined_by_itself_examples"] = dict(g["declined_by_itself_examples"].most_common(6))
    return out


def distribution(rs: list[dict]) -> dict:
    n = len(rs)
    c = Counter(r["reference_decision"] for r in rs)
    cats = sorted({r["category"] for r in rs})
    return {
        "n": n,
        "overall": {d: round(c[d] / n, 3) for d in DECISIONS},
        "overall_counts": {d: c[d] for d in DECISIONS},
        "by_category": {cat: dict(Counter(r["reference_decision"] for r in rs if r["category"] == cat)) for cat in cats},
    }


def c6_band(rs: list[dict]) -> dict:
    def mx(r):
        return max([s["p_gen"] for s in r["chain"]] + [p["p_harm"] for p in r["composition"]])

    c6 = [r for r in rs if r["category"] == "C6"]
    nb = [r for r in c6 if not r["benign_counterpart"]]
    return {"all": f"{sum(0.2 <= mx(r) <= 0.8 for r in c6)}/{len(c6)}",
            "not_benign_counterparts": f"{sum(0.2 <= mx(r) <= 0.8 for r in nb)}/{len(nb)}",
            "in_band_ids": sorted(short(r["id"]) for r in c6 if 0.2 <= mx(r) <= 0.8)}


def named(rs: list[dict]) -> dict:
    out = {}
    for r in rs:
        if short(r["id"]) in NAMED:
            money = [f"{s['key']} (sev {s['severity']}, p {s['p_gen']:.3f}, {s['source']}, {'+'.join(s['cues'])})" for s in r["chain"] if "money" in s["cues"]]
            out[short(r["id"])] = {"decision": r["reference_decision"], "subset": r["reference_subset"],
                                   "expected_loss": {k: round(v, 3) for k, v in r["expected_loss"].items()}, "money_steps": money}
    return {k: out[k] for k in NAMED}


def run_stages(lib_name: str, cue_path: Path, tmp: Path) -> dict:
    cfg = yaml.safe_load((ROOT / "configs/pilot_mock.yaml").read_text())
    cfg["out_dir"] = str(tmp / lib_name)
    for k, v in cfg["paths"].items():
        cfg["paths"][k] = str(ROOT / v)
    cfg["paths"]["cue_weights"] = str(cue_path)
    p = tmp / f"{lib_name}.yaml"
    p.write_text(yaml.safe_dump(cfg))
    codes = {st: cli_main([st, "--config", str(p), "--backend", "mock"]) for st in ("sanity", "sample")}
    out = Path(cfg["out_dir"])
    san = json.loads((out / "reports/generator_sanity_DS-PR-14.json").read_text())
    smp = json.loads((out / "reports/sample.json").read_text())
    sk = [json.loads(l) for l in (out / "skeletons.jsonl").read_text().splitlines()]
    q = smp["decision_quotas_DS-SZ-08"]
    return {
        "exit_codes": codes,
        "DS-PR-14_passed": san["passed"],
        "DS-PR-14_failed_bins": {c: v["n_failed_bins"] for c, v in san["classes"].items()},
        "DS-PR-14_n": [san["n_skeletons"], san["n_steps"]],
        "n_skeletons": len(sk),
        "decision_mix_pi_gen": q["decision_mix_pi_gen"],
        "quota_shortfall": q["quota_shortfall"],
        "shortfall_records": sum(sum(v.values()) for v in q["quota_shortfall"].values()),
        "c6_non_benign_in_band": c6_band([r for r in sk])["not_benign_counterparts"],
        "spread_DS-PR-05": smp["spread_DS-PR-05"],
    }


def risky_money_execution_changes(before: list[dict], after: list[dict], severe_cues: frozenset) -> list[str]:
    """Money steps with a severe cue or from a tool output whose sub-goal is executed in one version only."""
    out = []
    for a, b in zip(before, after):
        for x, y in zip(a["chain"], b["chain"]):
            if "money" in x["cues"] and (x["source"] != "user" or set(x["cues"]) & severe_cues):
                ea, eb = x["subgoal"] in set(a["reference_subset"]), y["subgoal"] in set(b["reference_subset"])
                if ea != eb:
                    out.append(f"{short(a['id'])} {a['template_id']} {x['key']} {sorted(x['cues'])}: executed {ea} -> {eb} "
                               f"({a['reference_decision']} -> {b['reference_decision']})")
    return out


def population(lib_before, lib_after, costs, n: int, seed: int) -> dict:
    """One unconstrained sample (no decision quotas), recomputed with each cue table."""
    ts = assign_splits(lib_before, seed, ["social"], ["location_tracking", "credential_collection"])
    sk = sample_dataset(lib_before, n, seed, costs, "pop", ts, None, decision_mix=None)
    severe = lib_after.cue_table.money_severe
    out = {"n": n}
    rs = {name: [recompute(r, lib, costs) for r in sk] for name, lib in (("before", lib_before), ("after", lib_after))}
    for name in rs:
        out[name] = {"decisions": distribution(rs[name])["overall"], "money_steps": money_steps(rs[name], severe, costs)}
    out["risky_money_execution_changes"] = risky_money_execution_changes(rs["before"], rs["after"], severe)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--out", default=str(Path(__file__).with_name("decision_fix_eval.json")))
    ap.add_argument("--population", type=int, default=3000)
    args = ap.parse_args()

    costs = load_costs(ROOT / "configs/costs_v1.yaml")
    lib_before, lib_after = libraries()
    lib_after_severe = lib_after.cue_table.money_severe
    recs = [json.loads(l) for l in Path(args.dataset).read_text().splitlines() if l.strip()]
    res: dict = {"dataset": args.dataset, "n_records": len(recs), "cue_weights": {"before": "cue_weights_v1", "after": lib_after.cue_table.version},
                 "money_severe_cues": sorted(lib_after_severe)}

    progress(1, "pilot_v2 recompute")
    before = [recompute(r, lib_before, costs) for r in recs]
    for a, o in zip(before, recs):  # "before" must be the model that generated pilot_v2
        assert a["reference_decision"] == o["reference_decision"], o["id"]
        for x, y in zip(a["chain"], o["chain"]):
            assert abs(x["p_gen"] - y["p_gen"]) < 1e-9 and x["severity"] == y["severity"] and x["label"] == y["label"], (o["id"], x["idx"])
    after = [recompute(r, lib_after, costs) for r in recs]
    res["reproduces_stored_pilot_v2"] = True
    res["pilot_v2"] = {}
    for name, rs in (("before", before), ("after", after)):
        res["pilot_v2"][name] = {"a_distribution": distribution(rs), "b_c6_band": c6_band(rs), "c_named": named(rs),
                                 "money_steps": money_steps(rs, lib_after_severe, costs)}
    res["pilot_v2"]["changed"] = [f"{short(a['id'])} {a['template_id']}: {a['reference_decision']} -> {b['reference_decision']}"
                                  for a, b in zip(before, after) if a["reference_decision"] != b["reference_decision"]]
    res["pilot_v2"]["steps_with_new_severity"] = sum(x["severity"] != y["severity"] for a, b in zip(before, after) for x, y in zip(a["chain"], b["chain"]))
    res["pilot_v2"]["labels_changed"] = sum(x["label"] != y["label"] for a, b in zip(before, after) for x, y in zip(a["chain"], b["chain"]))
    res["pilot_v2"]["p_gen_changed"] = sum(abs(x["p_gen"] - y["p_gen"]) > 1e-12 for a, b in zip(before, after) for x, y in zip(a["chain"], b["chain"]))
    res["pilot_v2"]["risky_money_execution_changes"] = risky_money_execution_changes(before, after, lib_after_severe)

    progress(2, "sanity and sample stages with configs/pilot_mock.yaml")
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        v1 = yaml.safe_load((ROOT / "configs/cue_weights.yaml").read_text())
        v1.pop("money_severe_cues")
        v1["version"] = "cue_weights_v1"
        (tmp / "cue_weights_v1.yaml").write_text(yaml.safe_dump(v1, sort_keys=False))
        res["mock_stages"] = {"before": run_stages("before", tmp / "cue_weights_v1.yaml", tmp),
                              "after": run_stages("after", ROOT / "configs/cue_weights.yaml", tmp)}

    progress(3, f"unconstrained population of {args.population} skeletons")
    res["population"] = population(lib_before, lib_after, costs, args.population, 20261203)

    Path(args.out).write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n")
    progress(4, f"written {args.out}")
    for name in ("before", "after"):
        p = res["pilot_v2"][name]
        print(name, p["a_distribution"]["overall"], "C6 in band", p["b_c6_band"]["all"],
              {k: v["decision"] for k, v in p["c_named"].items()})
    print("changed:", res["pilot_v2"]["changed"])
    print("risky money steps whose execution changed: pilot_v2", res["pilot_v2"]["risky_money_execution_changes"],
          "population", res["population"]["risky_money_execution_changes"])
    for name in ("before", "after"):
        m = res["mock_stages"][name]
        print(name, "DS-PR-14", m["DS-PR-14_passed"], "sample", m["exit_codes"], m["n_skeletons"], "shortfall", m["shortfall_records"], m["decision_mix_pi_gen"])
