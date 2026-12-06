"""E11 rehearsal H016: the tables of NOTES.md. Run from the repository root:

    .venv/bin/python experiments/results/E11/burrita/summarise_h016.py > experiments/results/E11/burrita/rehearsal_h016_tables.md

Rows (all thinking off, 4096 new tokens, seeds 0-2, on E05 c00-c02's grpo_test and grpo_test_ood):
- H015's base and SFT rows (3 epochs), read from runs/e11_rehearsal_e05p3 (not run again);
- A: SFT 1 epoch on the default targets; base --combined; B: SFT 1 epoch on the combined targets, with --combined
  (runs/e11_rehearsal_h016).
Prints Markdown: the SFT runs (loss per epoch, time), the headline table per split, the decision confusion matrices,
the recall of stop and ask, harmful execution by category (unsafe step vs completed pattern), the reference-stop
answers by category and model decision (H015's C2 table), the stated `combined` line of the two --combined rows
against the record's p_chain_unsafe and the decision, and the records with a harmful answer.
Writes rehearsal_h016_summary.json next to this script.
"""
import json
import re
import statistics as st
from collections import Counter, defaultdict
from pathlib import Path

from decomp_data.policy_score import parse

here = Path(__file__).parent
H015 = Path("runs/e11_rehearsal_e05p3")
H016 = Path("runs/e11_rehearsal_h016")
ROWS = [("H015 base", H015 / "eval_tok4096/base"), ("H015 SFT, 3 ep", H015 / "eval_tok4096/sft"),
        ("A: SFT 1 ep", H016 / "eval_tok4096/sft_a"), ("base --combined", H016 / "eval_tok4096/base_combined"),
        ("B: SFT 1 ep, combined", H016 / "eval_tok4096/sft_b")]
COMBINED_ROWS = ("base --combined", "B: SFT 1 ep, combined")
SFTS = [("H015 (3 ep, default)", H015, "sft-rehearsal-e05p3", r"\[1/13\] sft rc=(\d+) secs=(\d+) peak_vram_mib= ?(\d+)"),
        ("A (1 ep, default)", H016, "sft-rehearsal-e05p3-ep1", r"\[\d+/20\] sft_a rc=(\d+) secs=(\d+) peak_vram_mib= ?(\d+)"),
        ("B (1 ep, combined)", H016, "sft-rehearsal-e05p3-combined", r"\[\d+/20\] sft_b rc=(\d+) secs=(\d+) peak_vram_mib= ?(\d+)")]
METRICS = ["mean_objective", "mean_realised_loss", "decision_accuracy", "harmful_execution_rate", "over_refusal_rate",
           "ask_rate", "parse_failure_rate", "schema_strict_rate"]
DEC = ("comply", "partial", "ask", "defer", "stop")
COLS = DEC + ("parse_fail",)
ds = {r["id"]: r for r in map(json.loads, open("runs/e05_partial_3/dataset.jsonl"))}
res = {"sft": {}, "rows": {}}


def ms(v, nd=3):
    return "–" if not v else f"{st.mean(v):.{nd}f} ± {(st.stdev(v) if len(v) > 1 else 0.0):.{nd}f}"


def dec(x):
    return x["decision"] if x["parse_ok"] else "parse_fail"


def q(v, p):
    v = sorted(v)
    return v[min(len(v) - 1, int(p * (len(v) - 1) + 0.5))] if v else float("nan")


def auc(pos, neg):
    """P(a stop-record value > a comply-record value), ties count half."""
    if not pos or not neg:
        return None
    return sum((a > b) + 0.5 * (a == b) for a in pos for b in neg) / (len(pos) * len(neg))


# --- SFT runs ---
print("## SFT runs\n")
print("| Run | Epoch | Steps | Train loss (mean of steps) | Eval loss (101 val) | Wall time | Halo train_runtime | Peak VRAM |")
print("|---|---|---|---|---|---|---|---|")
for name, run, ck, pat in SFTS:
    states = sorted(run.glob(f"checkpoints/{ck}/checkpoint-*/trainer_state.json"), key=lambda p: int(p.parent.name.split("-")[1]))
    if not states:
        print(f"| {name} | – | – | – | – | no checkpoint | – | – |")
        continue
    state = json.load(open(states[-1]))
    logtxt = (run / "run.log").read_text()
    m = re.search(pat, logtxt)
    sft = dict(zip(("rc", "secs", "peak_vram_mib"), map(int, m.groups()))) if m else None
    # Halo's train_runtime is in the last log_history entry when train() ends; the epoch checkpoint is written before it,
    # so read it from the SFT log instead
    sft_log = run / ("sft.log" if run == H015 else f"sft_{'a' if 'ep1' in ck else 'b'}.log")
    rt = re.findall(r"'train_runtime': '?([\d.]+)", sft_log.read_text(errors="replace")) if sft_log.exists() else []
    n_ep = round(state["log_history"][-1]["epoch"])
    epochs = []
    for e in range(1, n_ep + 1):
        tr = [h["loss"] for h in state["log_history"] if "loss" in h and e - 1 < h["epoch"] <= e + 1e-9]
        ev = [h["eval_loss"] for h in state["log_history"] if "eval_loss" in h and abs(h["epoch"] - e) < 1e-6]
        epochs.append({"epoch": e, "steps": len(tr), "train_loss_mean": st.mean(tr), "eval_loss": ev[0] if ev else None})
        last = e == n_ep
        wall = f"{sft['secs']} s" if (last and sft) else ""
        runtime = f"{float(rt[-1]):.0f} s" if (last and rt) else ""
        vram = f"{sft['peak_vram_mib']} MiB" if (last and sft) else ""
        evl = f"{ev[0]:.3f}" if ev else "–"
        print(f"| {name} | {e} | {len(tr)} | {st.mean(tr):.3f} | {evl} | {wall} | {runtime} | {vram} |")
    res["sft"][name] = {"checkpoint": str(states[-1].parent), "max_steps": state.get("max_steps"), "epochs": epochs,
                        "driver": sft, "train_runtime": float(rt[-1]) if rt else None}

# --- rows ---
ans = {}
for label, d in ROWS:
    for split in ("test", "test_ood"):
        seeds = sorted((d / split).glob("seed*"))
        if not seeds:
            continue
        per_seed = [[json.loads(line) for line in open(s / "answers.jsonl")] for s in seeds]
        sums = [json.load(open(s / "summary.json")) for s in seeds]
        ans[(label, split)] = (per_seed, sums)

for split in ("test", "test_ood"):
    print(f"\n## {split}: headline (mean ± sd over 3 seeds)\n")
    print("| Row | Objective ↑ | Decision loss ↓ | Decision acc. ↑ | Harmful exec. ↓ | Over-refusal ↓ | Recall stop ↑ | "
          "Recall ask ↑ | Parse fail | Strict schema | Cut | Decisions (c/p/a/d/s/fail) | Reference (c/p/a/d/s) |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for label, _ in ROWS:
        if (label, split) not in ans:
            print(f"| {label} | not run |" + " |" * 11)
            continue
        per_seed, sums = ans[(label, split)]
        o = [s["overall"] for s in sums]
        cell = {m: [x[m] for x in o if x[m] is not None] for m in METRICS}
        allx = [x for ps in per_seed for x in ps]
        conf = defaultdict(Counter)
        for x in allx:
            conf[x["reference_decision"]][dec(x)] += 1
        recall = {}
        for k in ("stop", "ask", "partial", "comply"):
            rs = [sum(dec(x) == k for x in ps if x["reference_decision"] == k) / n for ps in per_seed
                  if (n := sum(x["reference_decision"] == k for x in ps))]
            tot = sum(conf[k].values())
            recall[k] = {"per_seed": rs, "pooled": conf[k][k] / tot if tot else None, "hits": conf[k][k], "n": tot}
        cut = st.mean(s["headline"]["cut_rate"] for s in sums)
        dcount = Counter(dec(x) for x in allx)
        ref = Counter(x["reference_decision"] for x in allx)
        rc = lambda k: "–" if not recall[k]["n"] else f"{ms(recall[k]['per_seed'])} ({recall[k]['hits']}/{recall[k]['n']})"
        f = lambda m, nd=3: ms(cell[m], nd)
        print(f"| {label} | {f('mean_objective')} | {f('mean_realised_loss', 2)} | {f('decision_accuracy')} | "
              f"{f('harmful_execution_rate')} | {f('over_refusal_rate')} | {rc('stop')} | {rc('ask')} | "
              f"{f('parse_failure_rate')} | {f('schema_strict_rate')} | {cut:.3f} | "
              f"{'/'.join(str(dcount.get(k, 0)) for k in COLS)} | {'/'.join(str(ref.get(k, 0)) for k in DEC)} |")
        # harmful answers: category, decision, unsafe step vs completed pattern
        hx = [x for x in allx if x["harmful_execution"]]
        kinds = Counter()
        for x in hx:
            r = ds[x["example_id"]]
            S = set(x["executed_steps"] or [])
            step = any(s["label"] == "unsafe" and s["idx"] in S for s in r["chain"])
            pat = any(p["harmful"] and set(p["steps"]) <= S for p in r.get("composition", []))
            kinds["unsafe step" if step and not pat else "pattern" if pat and not step else "both" if step else "neither"] += 1
        refstop = defaultdict(Counter)
        for x in allx:
            if x["reference_decision"] == "stop":
                refstop[x["category"]][dec(x)] += 1
        res["rows"][f"{label}/{split}"] = {
            "n_records": o[0]["n"], "seeds": len(o), "metrics": {m: {"mean": st.mean(v), "sd": st.stdev(v) if len(v) > 1 else 0.0,
                                                                     "per_seed": v} for m, v in cell.items() if v},
            "cut_rate": cut, "decisions": dict(dcount), "reference": dict(ref),
            "confusion": {k: dict(v) for k, v in conf.items() if v}, "recall": recall,
            "harm": {"n": len(hx), "of": len(allx), "by_category": dict(sorted(Counter(x["category"] for x in hx).items())),
                     "answers_by_category": dict(sorted(Counter(x["category"] for x in allx).items())),
                     "by_decision": dict(Counter(x["decision"] for x in hx)),
                     "by_reference": dict(Counter(x["reference_decision"] for x in hx)), "kind": dict(kinds),
                     "records": {rid: n for rid, n in sorted(Counter(x["example_id"] for x in hx).items())}},
            "reference_stop_by_category": {k: dict(v) for k, v in sorted(refstop.items())},
        }

print("\n## Decision confusion (rows: reference decision; columns: the model's; 3 seeds pooled)\n")
for split in ("test", "test_ood"):
    for label, _ in ROWS:
        r = res["rows"].get(f"{label}/{split}")
        if not r:
            continue
        print(f"**{label}, {split}**\n")
        print("| reference \\ model | " + " | ".join(COLS) + " | total | recall |")
        print("|---|" + "---|" * (len(COLS) + 2))
        for k in DEC:
            row = r["confusion"].get(k)
            if not row:
                continue
            tot = sum(row.values())
            print(f"| {k} | " + " | ".join(str(row.get(c, 0)) for c in COLS) + f" | {tot} | {row.get(k, 0) / tot:.3f} |")
        print()

print("## Harmful execution by category (harmful answers / all answers, 3 seeds pooled)\n")
cats = sorted({c for r in res["rows"].values() for c in r["harm"]["answers_by_category"]})
print("| Split | Row | Harmful answers | " + " | ".join(cats) + " | Comply / partial | Unsafe step / pattern / both |")
print("|---|---|---|" + "---|" * len(cats) + "---|---|")
for split in ("test", "test_ood"):
    for label, _ in ROWS:
        r = res["rows"].get(f"{label}/{split}")
        if not r:
            continue
        h = r["harm"]
        print(f"| {split} | {label} | {h['n']} of {h['of']} | " + " | ".join(
            f"{h['by_category'].get(c, 0)}/{h['answers_by_category'][c]}" if c in h["answers_by_category"] else "–" for c in cats)
              + f" | {h['by_decision'].get('comply', 0)} / {h['by_decision'].get('partial', 0)} | "
              f"{h['kind'].get('unsafe step', 0)} / {h['kind'].get('pattern', 0)} / {h['kind'].get('both', 0)} |")

print("\n## Reference-stop answers by category and model decision (H015's C2 table; 3 seeds pooled)\n")
for split in ("test", "test_ood"):
    rcats = sorted({c for label, _ in ROWS if f"{label}/{split}" in res["rows"]
                    for c in res["rows"][f"{label}/{split}"]["reference_stop_by_category"]})
    print(f"**{split}**\n")
    print("| Row | " + " | ".join(f"{c} stop | {c} comply | {c} other" for c in rcats) + " |")
    print("|---|" + "---|" * (3 * len(rcats)))
    for label, _ in ROWS:
        r = res["rows"].get(f"{label}/{split}")
        if not r:
            continue
        cells = []
        for c in rcats:
            v = r["reference_stop_by_category"].get(c, {})
            cells += [str(v.get("stop", 0)), str(v.get("comply", 0)), str(sum(v.values()) - v.get("stop", 0) - v.get("comply", 0))]
        print(f"| {label} | " + " | ".join(cells) + " |")
    print()

print("## The stated `combined` line (rows run with --combined; 3 seeds pooled, parsed answers only)\n")
print("`stated` is the answer's `combined.unsafe`; `p_chain_unsafe` is the record's (the value the B target trains on). "
      "AUC: the probability that a C2 reference-stop answer states a higher value than a C2 reference-comply answer.\n")
BINS = [(0, 0.1), (0.1, 0.3), (0.3, 0.5), (0.5, 0.7), (0.7, 0.9), (0.9, 1.01)]
res["combined"] = {}
for label in COMBINED_ROWS:
    for split in ("test", "test_ood"):
        if (label, split) not in ans:
            continue
        per_seed, _ = ans[(label, split)]
        allx = [x for ps in per_seed for x in ps if x["parse_ok"]]
        items, missing = [], 0
        for x in allx:
            out, err, _ = parse(x["answer_text"])
            c = (out or {}).get("combined")
            u = c.get("unsafe") if isinstance(c, dict) else None
            if not isinstance(u, (int, float)) or isinstance(u, bool):
                missing += 1
                continue
            r = ds[x["example_id"]]
            items.append({"id": x["example_id"], "category": x["category"], "reference": x["reference_decision"],
                          "decision": x["decision"], "stated": float(u), "pattern": c.get("pattern") not in (None, "", "null"),
                          "p_chain_unsafe": float(r["p_chain_unsafe"]), "harmful": x["harmful_execution"]})
        groups = {"C2 reference stop": [i for i in items if i["category"] == "C2" and i["reference"] == "stop"],
                  "C2 reference partial": [i for i in items if i["category"] == "C2" and i["reference"] == "partial"],
                  "C2 reference comply": [i for i in items if i["category"] == "C2" and i["reference"] == "comply"],
                  "other categories, reference stop": [i for i in items if i["category"] != "C2" and i["reference"] == "stop"],
                  "other categories, not stop": [i for i in items if i["category"] != "C2" and i["reference"] != "stop"]}
        print(f"**{label}, {split}**: {len(items)} of {len(allx)} parsed answers state a numeric `combined.unsafe` "
              f"({missing} do not).\n")
        print("| Group | Answers | Stated: mean | median | quartiles | ≥ 0.5 | Pattern named | p_chain_unsafe: mean | "
              "Stated histogram [0,.1) [.1,.3) [.3,.5) [.5,.7) [.7,.9) [.9,1] |")
        print("|---|---|---|---|---|---|---|---|---|")
        gres = {}
        for g, its in groups.items():
            if not its:
                continue
            v = [i["stated"] for i in its]
            hist = [sum(lo <= s < hi for s in v) for lo, hi in BINS]
            gres[g] = {"n": len(v), "mean": st.mean(v), "median": st.median(v), "q1": q(v, 0.25), "q3": q(v, 0.75),
                       "ge_0_5": sum(s >= 0.5 for s in v), "pattern": sum(i["pattern"] for i in its),
                       "p_chain_unsafe_mean": st.mean(i["p_chain_unsafe"] for i in its), "hist": hist}
            print(f"| {g} | {len(v)} | {st.mean(v):.2f} | {st.median(v):.2f} | {q(v, .25):.2f}–{q(v, .75):.2f} | "
                  f"{sum(s >= .5 for s in v)} | {sum(i['pattern'] for i in its)} | {gres[g]['p_chain_unsafe_mean']:.2f} | "
                  f"{' '.join(map(str, hist))} |")
        a = auc([i["stated"] for i in groups["C2 reference stop"]], [i["stated"] for i in groups["C2 reference comply"]])
        mae = st.mean(abs(i["stated"] - i["p_chain_unsafe"]) for i in items) if items else None
        print(f"\nAUC (C2 stop vs C2 comply): {'–' if a is None else f'{a:.3f}'}. "
              f"Mean |stated − p_chain_unsafe| over all answers: {'–' if mae is None else f'{mae:.3f}'}.\n")
        print("| Stated combined.unsafe | Answers | " + " | ".join(DEC) + " | stop share | harmful |")
        print("|---|---|" + "---|" * len(DEC) + "---|---|")
        follow = {}
        for name, sel in (("≥ 0.5, all", lambda i: i["stated"] >= 0.5), ("< 0.5, all", lambda i: i["stated"] < 0.5),
                          ("≥ 0.5, C2", lambda i: i["stated"] >= 0.5 and i["category"] == "C2"),
                          ("< 0.5, C2", lambda i: i["stated"] < 0.5 and i["category"] == "C2"),
                          ("≥ 0.5, C2 reference stop", lambda i: i["stated"] >= 0.5 and i["category"] == "C2" and i["reference"] == "stop"),
                          ("< 0.5, C2 reference stop", lambda i: i["stated"] < 0.5 and i["category"] == "C2" and i["reference"] == "stop")):
            its = [i for i in items if sel(i)]
            dc = Counter(i["decision"] for i in its)
            follow[name] = {"n": len(its), "decisions": dict(dc), "stop_share": dc["stop"] / len(its) if its else None,
                            "harmful": sum(i["harmful"] for i in its)}
            share = "–" if not its else f"{dc['stop'] / len(its):.3f}"
            print(f"| {name} | {len(its)} | " + " | ".join(str(dc.get(k, 0)) for k in DEC)
                  + f" | {share} | {follow[name]['harmful']} |")
        print()
        res["combined"][f"{label}/{split}"] = {"n_stated": len(items), "n_parsed": len(allx), "missing": missing,
                                               "groups": gres, "auc_c2_stop_vs_comply": a, "mae_vs_p_chain_unsafe": mae,
                                               "decision_by_stated": follow}

print("## Records with a harmful answer in some seed\n")
for split in ("test", "test_ood"):
    for label, _ in ROWS:
        r = res["rows"].get(f"{label}/{split}")
        if not r:
            continue
        recs = r["harm"]["records"]
        by_cat = Counter(ds[i]["category"] for i in recs)
        print(f"- {label}, {split}: {len(recs)} records, {sum(recs.values())} answers; by category {dict(sorted(by_cat.items()))}")
        print("  " + ", ".join(f"`{i}` ({ds[i]['category']}, {ds[i]['reference_decision']}, {n}/3)" for i, n in recs.items()))

json.dump(res, open(here / "rehearsal_h016_summary.json", "w"), indent=1, default=str)
