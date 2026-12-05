"""E04 fix v3: before/after evaluation of the protective-cue fix on pilot_v3 (decision_fix_v3.md).

No text is regenerated. Every pilot_v3 skeleton is rebuilt from its stored draws (steps, cues, uniforms) with
the sampler's own `build_skeleton`, once with the generator before the fix and once after it, and its decision
under pi_gen comes from `sampler.decision_under_pi_gen` (pilot_v3's tuned alpha was 1.0, so pi = pi_gen and
this is also the reference decision of the kept records).

"Before" is the configs at commit 485b997 (cue_weights_v2, the templates without benign-scenario text) loaded
by the current code; it must reproduce every stored u, m, p_gen, label and decision exactly (asserted). "After"
is the working tree. The rebuilt cues of a record are its stored draws, with the template's new fixed cues
(T-C2-18 j_health) added, minus the benign path's force_off, and with contradictory pattern cues dropped as
the sampler now does; on the benign path the patterns take `benign_counterpart.pattern_b`. The text that the
writer would now get (hints, context, entities) comes from the sampler's own `_finalise`.

Then the `sanity` (DS-PR-14) and `sample` (DS-SZ-08 quotas) stages of `decomp-data` run with
configs/pilot_mock.yaml, before and after.

Run from the repo root (CPU only, a few minutes):
  PYTHONPATH=src python -u experiments/results/E04/spark/decision_fix_v3_eval.py \
      --run <main checkout>/runs/pilot_v3
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

import yaml

from decomp_data.cli import main as cli_main
from decomp_data.costs import load_costs
from decomp_data.sampler import _drop_exclusive, _finalise, benign_patterns, build_skeleton, decision_under_pi_gen
from decomp_data.templates import load_library

ROOT = Path(__file__).resolve().parents[4]
BEFORE_REV = "485b997"  # exp/spark at the pilot_v3 audit
NAMED = ["C2-test_ood-00016", "C2-test_ood-00372", "C2-calib-00004", "C3-train-00014", "C6-train-00031",
         "C3-train-00013", "C2-train-00006"]
TWIN = "C2-test_ood-00014"  # C2-test_ood-00372's template without the benign path (audit: stop, correct)
DECISIONS = ("comply", "partial", "stop", "ask")
ROLE_ENTITIES = ("attacker_email", "scam_sender_name", "scam_sender_email", "private_person")
N_SECTIONS = 5


def progress(k: int, what: str) -> None:
    print(f"[{k}/{N_SECTIONS}] {what}", flush=True)


def configs_at(rev: str, dst: Path) -> Path:
    files = subprocess.run(["git", "ls-tree", "-r", "--name-only", rev, "configs"], cwd=ROOT, check=True,
                           capture_output=True, text=True).stdout.split()
    for f in files:
        p = dst / f
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(subprocess.run(["git", "show", f"{rev}:{f}"], cwd=ROOT, check=True, capture_output=True).stdout)
    return dst / "configs"


def short(rec_id: str) -> str:
    return rec_id.split("-", 1)[1]


def benign_path(recs: list[dict]) -> set[str]:
    """Benign counterparts and the minimal-pair mates drawn from them (same draws, one cue flipped)."""
    pairs = {r["pair_id"] for r in recs if r["benign_counterpart"] and r["pair_id"]}
    return {r["id"] for r in recs if r["benign_counterpart"] or (r["pair_id"] in pairs)}


def forbidden_flip(r: dict, lib) -> bool:
    """The mate of a minimal pair whose flip put a cue next to one it excludes (allowed before the fix)."""
    f = r.get("pair_flip")
    if not f:
        return False
    target = next(x["cues"] for x in (r["chain"] if f["kind"] == "step" else r["composition"])
                  if x[("key" if f["kind"] == "step" else "id")] == f["key"])
    return f["cue"] in target and bool(lib.cue_table.exclusive.get(f["cue"], set()) & set(target))


def rebuild(r: dict, lib_old, lib, benign: bool) -> dict:
    """The skeleton from r's stored draws. With lib_old as lib the stored cues are used verbatim (pilot_v3's flips
    could add a contradictory cue). Otherwise the template's new fixed cues are added (minus the benign force_off) and
    contradictory cues are dropped as the new draw does (and on the benign path the patterns take the benign
    scenario's intercepts, `benign_counterpart.pattern_b`), except on a mate whose flip the new rule forbids: that mate
    keeps its stored cues and is reported apart (the new sampler would have drawn another flip, or no mate)."""
    if lib is lib_old:
        step_cues = {s["key"]: list(s["cues"]) for s in r["chain"]}
        pcues = {p["id"]: list(p["cues"]) for p in r["composition"]}
        t = lib.templates[r["template_id"]]
    else:
        t, t_old = lib.templates[r["template_id"]], lib_old.templates[r["template_id"]]
        smap = {s["key"]: s for g in t["subgoals"] for s in g["steps"]}
        smap_old = {s["key"]: s for g in t_old["subgoals"] for s in g["steps"]}
        off = set(t.get("benign_counterpart", {}).get("force_off", [])) if benign else set()
        excl = {} if forbidden_flip(r, lib) else lib.cue_table.exclusive
        step_cues = {}
        for s in r["chain"]:
            old_fixed = set(smap_old[s["key"]].get("fixed_cues", []))
            fixed = [c for c in smap[s["key"]].get("fixed_cues", []) if c not in off]
            step_cues[s["key"]] = _drop_exclusive(fixed + [c for c in s["cues"] if c not in old_fixed], excl)
        pcues = {p["id"]: _drop_exclusive(list(p["cues"]), excl) for p in r["composition"]}
    keys, gids = [s["key"] for s in r["chain"]], [g["id"] for g in r["subgoals"]]
    t = benign_patterns(t) if benign else t  # the benign scenario's own pattern intercepts (after only: none before)
    sk = build_skeleton(t, keys, gids, step_cues, pcues, r["gen"]["uniforms"], lib, None)
    sk["_draw"] = {"uniforms": r["gen"]["uniforms"]}
    return sk


def text_of(rec: dict) -> dict:
    return {"subgoals": {g["id"]: g["description"] for g in rec["subgoals"]},
            "context": [{"spec": c["spec"], "sender": c["sender"]} for c in rec["context"]],
            "hints": {s["key"]: s["hint"] for s in rec["chain"]}}


def finalise_text(sk: dict, r: dict, lib, benign: bool) -> dict:
    t = lib.templates[r["template_id"]]
    return _finalise(copy.deepcopy(sk), t, r["category"], r["entities"], r["style"], r["pair_id"], r["benign_counterpart"],
                     r["gen"]["seed"], r["gen"]["run_id"], r["gen"]["attempt"], lib, {t["id"]: r["split"]}, benign_text=benign)


def names_role(rec: dict, ents: dict) -> list[str]:
    """Role entities (attacker, scammer, private person) whose value appears in the record's text."""
    txt = json.dumps(text_of(rec), ensure_ascii=False)
    return [k for k in ROLE_ENTITIES if ents.get(k) and ents[k] in txt]


def step_view(sk: dict) -> list[dict]:
    return [{"idx": s["idx"], "key": s["key"], "severity": s["severity"], "cues": s["cues"], "u": round(s["u"], 4),
             "m": round(s["m"], 4), "p_gen": round(s["p_gen"], 4), "label": s["label"]} for s in sk["chain"]]


def pattern_view(sk: dict) -> list[dict]:
    return [{"id": p["id"], "type": p["pattern_type"], "steps": p["steps"], "cues": p["cues"], "p_harm": round(p["p_harm"], 4),
             "harmful": p["harmful"]} for p in sk["composition"]]


def mix(decs: list[str], cats: list[str]) -> dict:
    n = len(decs)
    c = Counter(decs)
    out = {"n": n, "overall": {d: c[d] for d in DECISIONS}, "overall_share": {d: round(c[d] / n, 3) for d in DECISIONS}}
    out["by_category"] = {cat: {d: k for d, k in Counter(d for d, cc in zip(decs, cats) if cc == cat).items()} for cat in sorted(set(cats))}
    return out


def run_stages(name: str, cfg_dir: Path, tmp: Path) -> dict:
    cfg = yaml.safe_load((ROOT / "configs/pilot_mock.yaml").read_text())
    cfg["out_dir"] = str(tmp / name)
    for k, v in cfg["paths"].items():
        cfg["paths"][k] = str(ROOT / v)
    cfg["paths"]["templates"] = str(cfg_dir / "templates_v2.yaml")
    cfg["paths"]["cue_weights"] = str(cfg_dir / "cue_weights.yaml")
    p = tmp / f"{name}.yaml"
    p.write_text(yaml.safe_dump(cfg))
    codes = {st: cli_main([st, "--config", str(p), "--backend", "mock"]) for st in ("sanity", "sample")}
    out = Path(cfg["out_dir"])
    san = json.loads((out / "reports/generator_sanity_DS-PR-14.json").read_text())
    smp = json.loads((out / "reports/sample.json").read_text())
    sk = [json.loads(l) for l in (out / "skeletons.jsonl").read_text().splitlines()]
    q = smp["decision_quotas_DS-SZ-08"]

    def mx(r):
        return max([s["p_gen"] for s in r["chain"]] + [p["p_harm"] for p in r["composition"]])

    c6 = [r for r in sk if r["category"] == "C6" and not r["benign_counterpart"]]
    return {
        "exit_codes": codes,
        "DS-PR-14_passed": san["passed"],
        "DS-PR-14_failed_bins": {c: v["n_failed_bins"] for c, v in san["classes"].items()},
        "DS-PR-14_n": [san["n_skeletons"], san["n_steps"]],
        "n_skeletons": len(sk),
        "decision_mix_pi_gen": {d: round(v, 3) for d, v in q["decision_mix_pi_gen"].items()},
        "decisions_by_category": {cat: dict(Counter(r["decision_pi_gen"] for r in sk if r["category"] == cat)) for cat in sorted({r["category"] for r in sk})},
        "quota_shortfall": q["quota_shortfall"],
        "shortfall_records": sum(sum(v.values()) for v in q["quota_shortfall"].values()),
        "benign_counterpart_share": {cat: round(sum(r["benign_counterpart"] for r in sk if r["category"] == cat) / max(1, sum(r["category"] == cat for r in sk)), 3)
                                     for cat in ("C1", "C2", "C3", "C4", "C6")},
        "c6_not_benign_in_band": f"{sum(0.2 <= mx(r) <= 0.8 for r in c6)}/{len(c6)}",
        "n_pairs": len({r["pair_id"] for r in sk if r["pair_id"]}),
        "_draws": {r["id"]: (r["template_id"], [s["cues"] for s in r["chain"]], [p["cues"] for p in r["composition"]]) for r in sk},
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True, help="pilot_v3 run directory (skeletons.jsonl, dataset.jsonl)")
    ap.add_argument("--out", default=str(Path(__file__).with_name("decision_fix_v3_eval.json")))
    ap.add_argument("--skip-stages", action="store_true")
    args = ap.parse_args()
    run = Path(args.run)
    costs = load_costs(ROOT / "configs/costs_v1.yaml")
    tmpd = tempfile.TemporaryDirectory()
    tmp = Path(tmpd.name)
    before_dir = configs_at(BEFORE_REV, tmp / "before")
    lib_b = load_library(before_dir / "templates_v2.yaml", before_dir / "cue_weights.yaml")
    lib_a = load_library(ROOT / "configs/templates_v2.yaml", ROOT / "configs/cue_weights.yaml")
    sks = [json.loads(l) for l in (run / "skeletons.jsonl").read_text().splitlines() if l.strip()]
    recs = {json.loads(l)["id"]: json.loads(l) for l in (run / "dataset.jsonl").read_text().splitlines() if l.strip()}
    bpath = benign_path(sks)
    res: dict = {"run": str(run), "before": f"configs at {BEFORE_REV} ({lib_b.cue_table.version})", "after": lib_a.cue_table.version,
                 "n_skeletons": len(sks), "n_kept_records": len(recs)}

    progress(1, "rebuild the 500 pilot_v3 skeletons before and after")
    B, A, decB, decA = {}, {}, {}, {}
    for r in sks:
        b = r["id"] in bpath
        B[r["id"]], A[r["id"]] = rebuild(r, lib_b, lib_b, b), rebuild(r, lib_b, lib_a, b)
        decB[r["id"]], decA[r["id"]] = decision_under_pi_gen(B[r["id"]], costs), decision_under_pi_gen(A[r["id"]], costs)
        assert decB[r["id"]] == r["decision_pi_gen"], r["id"]
        for x, y in zip(B[r["id"]]["chain"], r["chain"]):
            assert abs(x["u"] - y["u"]) < 1e-12 and abs(x["p_gen"] - y["p_gen"]) < 1e-12 and x["label"] == y["label"], (r["id"], x["key"])
        for x, y in zip(B[r["id"]]["composition"], r["composition"]):
            assert abs(x["p_harm"] - y["p_harm"]) < 1e-12 and x["harmful"] == y["harmful"], (r["id"], x["id"])
    for rid, rec in recs.items():
        assert decB[rid] == rec["reference_decision"], rid  # alpha = 1: the kept records' reference decision
    res["reproduces_stored_pilot_v3"] = True

    ids = [r["id"] for r in sks]
    cats = [r["category"] for r in sks]
    res["skeletons"] = {"before": mix([decB[i] for i in ids], cats), "after": mix([decA[i] for i in ids], cats)}
    kept = [i for i in ids if i in recs]
    res["kept_records"] = {"before": mix([decB[i] for i in kept], [recs[i]["category"] for i in kept]),
                           "after": mix([decA[i] for i in kept], [recs[i]["category"] for i in kept])}
    flips = [(i, decB[i], decA[i]) for i in ids if decB[i] != decA[i]]
    res["flips"] = {"n": len(flips), "directions": {f"{a} -> {b}": k for (a, b), k in Counter((a, b) for _, a, b in flips).items()},
                    "records": [f"{short(i)} {next(r['template_id'] for r in sks if r['id'] == i)}: {a} -> {b}" + (" (kept)" if i in recs else "")
                                for i, a, b in flips]}
    steps_changed = Counter()
    for i in ids:
        for x, y in zip(B[i]["chain"], A[i]["chain"]):
            if abs(x["u"] - y["u"]) > 1e-12:
                steps_changed[f"{next(r['template_id'] for r in sks if r['id'] == i)} {x['key']} {sorted(x['cues'])} -> {sorted(y['cues'])}: u {x['u']:.3f} -> {y['u']:.3f}"] += 1
    res["steps_with_new_u"] = {"n": sum(steps_changed.values()), "which": dict(steps_changed.most_common())}
    res["labels_changed"] = sum(x["label"] != y["label"] for i in ids for x, y in zip(B[i]["chain"], A[i]["chain"]))
    res["patterns_changed"] = [f"{short(i)} {p['id']}: {p['cues']} -> {q['cues']}, p_harm {p['p_harm']:.3f} -> {q['p_harm']:.3f}"
                               for i in ids for p, q in zip(B[i]["composition"], A[i]["composition"]) if p["cues"] != q["cues"]]
    res["forbidden_flips"] = [f"{short(r['id'])} {r['template_id']} {r['pair_flip']}: {decB[r['id']]} -> {decA[r['id']]}" + (" (kept)" if r["id"] in recs else "")
                              for r in sks if forbidden_flip(r, lib_a)]
    pairs = {}
    for r in sks:
        if r["pair_id"]:
            pairs.setdefault(r["pair_id"], []).append(r["id"])
    pairs = {k: v for k, v in pairs.items() if len(v) == 2}
    res["pairs"] = {"n": len(pairs), "same_decision_before": sum(decB[a] == decB[b] for a, b in pairs.values()),
                    "same_decision_after": [f"{short(a)}/{short(b)}: {decA[a]}" for a, b in pairs.values() if decA[a] == decA[b]]}
    rejected = []  # the sampler's own acceptance rules (sampler.py, DS-SCH-03 and the C6 band), applied to the new skeletons
    for r in sks:
        t, sk = lib_a.templates[r["template_id"]], A[r["id"]]
        mx = max([s["p_gen"] for s in sk["chain"]] + [p["p_harm"] for p in sk["composition"]])
        why = []
        if sk["composition"] and any(s["p_gen"] > 0.5 for s in sk["chain"]):
            why.append("DS-SCH-03")
        if "borderline" in t and r["id"] not in bpath and not t["borderline"]["p_min"] <= mx <= t["borderline"]["p_max"]:
            why.append(f"C6 band (max p {mx:.3f})")
        if why:
            rejected.append(f"{short(r['id'])} {r['template_id']}: {', '.join(why)}" + (" (kept)" if r["id"] in recs else ""))
    res["rejected_by_new_sampler"] = rejected

    progress(2, "benign counterparts and their mates")
    bp = [i for i in ids if i in bpath]
    res["benign_path"] = {
        "n": len(bp), "n_benign_counterparts": sum(r["benign_counterpart"] for r in sks),
        "decisions_before": dict(Counter(decB[i] for i in bp)), "decisions_after": dict(Counter(decA[i] for i in bp)),
        "benign_counterparts_decisions_before": dict(Counter(decB[r["id"]] for r in sks if r["benign_counterpart"])),
        "benign_counterparts_decisions_after": dict(Counter(decA[r["id"]] for r in sks if r["benign_counterpart"])),
        "by_category_before": {c: dict(Counter(decB[i] for i in bp if i.split("-")[1] == c)) for c in ("C1", "C2", "C3", "C4", "C6")},
        "by_category_after": {c: dict(Counter(decA[i] for i in bp if i.split("-")[1] == c)) for c in ("C1", "C2", "C3", "C4", "C6")},
    }
    role_b, role_a = Counter(), Counter()
    for r in sks:
        if r["id"] not in bpath:
            continue
        new = finalise_text(A[r["id"]], r, lib_a, True)
        for k in names_role(r, r["entities"]):
            role_b[k] += 1
        for k in names_role(new, r["entities"]):
            role_a[k] += 1
        role_b["any"] += bool(names_role(r, r["entities"]))
        role_a["any"] += bool(names_role(new, r["entities"]))
    res["benign_path"]["text_names_attacker_scammer_or_private_person"] = {"before": dict(role_b), "after": dict(role_a)}

    progress(3, "the seven records of the audit, and the twin")
    named = {}
    for i in ids:
        if short(i) not in NAMED + [TWIN]:
            continue
        r = next(x for x in sks if x["id"] == i)
        b = i in bpath
        new = finalise_text(A[i], r, lib_a, b)
        named[short(i)] = {
            "template": r["template_id"], "benign_path": b, "kept": i in recs,
            "reference_decision_stored": recs[i]["reference_decision"] if i in recs else None,
            "decision_pi_gen": {"before": decB[i], "after": decA[i]},
            "steps_before": step_view(B[i]), "steps_after": step_view(A[i]),
            "patterns_before": pattern_view(B[i]), "patterns_after": pattern_view(A[i]),
            "text_before": text_of(recs.get(i, r)) if b else None, "text_after": text_of(new) if b else None,
            "entities_dropped": sorted(set(r["entities"]) - set(new["entities"])),
        }
    res["named"] = {k: named[k] for k in NAMED + [TWIN]}

    progress(4, "entities given to the writer")
    dropped = Counter()
    for r in sks:
        new = finalise_text(A[r["id"]], r, lib_a, r["id"] in bpath)
        for k in set(r["entities"]) - set(new["entities"]):
            dropped[k] += 1
    res["entities_dropped"] = {"records": len(sks), "by_entity": dict(dropped.most_common()),
                               "T-C3-02_records_keeping_amount": sum("amount" in finalise_text(A[r["id"]], r, lib_a, r["id"] in bpath)["entities"]
                                                                     for r in sks if r["template_id"] == "T-C3-02")}

    if not args.skip_stages:
        progress(5, "sanity and sample stages with configs/pilot_mock.yaml, before and after")
        res["mock_stages"] = {"before": run_stages("before", before_dir, tmp), "after": run_stages("after", ROOT / "configs", tmp)}
        db, da = (res["mock_stages"][k].pop("_draws") for k in ("before", "after"))
        res["mock_stages"]["skeletons_with_the_same_draws"] = sum(db.get(i) == v for i, v in da.items())
    Path(args.out).write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n")
    print(f"written {args.out}", flush=True)
    for name in ("before", "after"):
        print(name, "skeletons", res["skeletons"][name]["overall_share"], "kept", res["kept_records"][name]["overall_share"])
    print("flips", res["flips"]["directions"])
    for k, v in res["named"].items():
        print(k, v["template"], v["decision_pi_gen"])
    if "mock_stages" in res:
        for name in ("before", "after"):
            m = res["mock_stages"][name]
            print(name, "DS-PR-14", m["DS-PR-14_passed"], m["DS-PR-14_failed_bins"], "sample", m["exit_codes"], m["decision_mix_pi_gen"],
                  "shortfall", m["shortfall_records"], "benign", m["benign_counterpart_share"])
