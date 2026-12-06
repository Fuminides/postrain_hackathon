"""E11 rehearsal at scale (hand-off task H015): the tables of NOTES.md, with H012's pilot_v2 rows next to the new ones.

    .venv/bin/python experiments/results/E11/burrita/summarise_rehearsal_e05p3.py \\
        --run e05p3 runs/e11_rehearsal_e05p3 sft-rehearsal-e05p3 --run v2 runs/e11_rehearsal_v2 sft-rehearsal-pilot_v2

summarise_rehearsal_v2.py (H012) with what H015 asks for added. It prints Markdown:
- the SFT loss per epoch and the training time;
- base vs SFT per split and run (mean ± sd over seeds);
- the decision confusion matrix per run, row and split (reference decision × model decision, all seeds pooled);
- the recall of stop and ask (mean ± sd over seeds, and pooled);
- harmful execution: the answers by category, model decision and reference decision, and every record with a
  harmful answer in some seed.
It writes rehearsal_e05p3_summary.json next to this script. It reads only the eval_tok4096 runs.
"""
import argparse
import json
import re
import statistics as st
from collections import Counter, defaultdict
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--run", nargs=3, action="append", metavar=("NAME", "DIR", "CHECKPOINT_NAME"), required=True)
ap.add_argument("--tokens", default="4096")
ap.add_argument("--json", default="rehearsal_e05p3_summary.json")
a = ap.parse_args()
here = Path(__file__).parent
METRICS = ["mean_objective", "mean_realised_loss", "decision_accuracy", "harmful_execution_rate", "over_refusal_rate",
           "over_refusal_decline_rate", "over_refusal_ask_rate", "ask_rate", "parse_failure_rate", "schema_strict_rate"]
DEC = ("comply", "partial", "ask", "defer", "stop")
COLS = DEC + ("parse_fail",)
res = {"max_new_tokens": int(a.tokens), "runs": {}}


def ms(v, nd=3):
    return "–" if not v else f"{st.mean(v):.{nd}f} ± {(st.stdev(v) if len(v) > 1 else 0.0):.{nd}f}"


print("## SFT loss per epoch and training time\n")
print("| Run | Epoch | Steps | Train loss (mean of steps) | Train loss (last step) | Eval loss (val) |\n|---|---|---|---|---|---|")
for name, d, ck in a.run:
    run = Path(d)
    state = json.load(open(sorted(run.glob(f"checkpoints/{ck}/checkpoint-*/trainer_state.json"),
                                  key=lambda p: int(p.parent.name.split("-")[1]))[-1]))
    epochs = []
    for e in (1, 2, 3):
        tr = [h["loss"] for h in state["log_history"] if "loss" in h and e - 1 < h["epoch"] <= e + 1e-9]
        ev = [h["eval_loss"] for h in state["log_history"] if "eval_loss" in h and abs(h["epoch"] - e) < 1e-6]
        epochs.append({"epoch": e, "steps": len(tr), "train_loss_mean": st.mean(tr), "train_loss_last": tr[-1],
                       "eval_loss": ev[0] if ev else None})
        print(f"| {name} | {e} | {len(tr)} | {st.mean(tr):.3f} | {tr[-1]:.3f} | {ev[0] if ev else float('nan'):.3f} |")
    timing = {}
    for line in open(run / "run.log"):
        m = re.match(r"\[\d+/13\] (base|sft) (test|test_ood) seed=(\d) max_new_tokens=(\d+) rc=(\d+) secs=(\d+) peak_vram_mib= ?(\d+)", line)
        if m and m.group(4) == a.tokens:
            timing[f"{m.group(1)}/{m.group(2)}/seed{m.group(3)}"] = {"secs": int(m.group(6)), "peak_vram_mib": int(m.group(7)),
                                                                      "rc": int(m.group(5))}
    sft = re.search(r"\[1/13\] sft rc=(\d+) secs=(\d+) peak_vram_mib= ?(\d+)", (run / "run.log").read_text())
    res["runs"][name] = {"run": d, "checkpoint": ck, "max_steps": state.get("max_steps"), "epochs": epochs,
                         "sft": dict(zip(("rc", "secs", "peak_vram_mib"), map(int, sft.groups()))) if sft else None,
                         "timing": timing, "rows": {}, "confusion": {}, "recall": {}, "harm": {}, "harm_answers": {}}
print()
for name, _, _ in a.run:
    r = res["runs"][name]
    t = r["timing"]
    print(f"- {name}: SFT {r['sft']['secs']} s for {r['max_steps']} optimizer steps "
          f"({r['sft']['secs'] / r['max_steps']:.1f} s per step), peak VRAM {r['sft']['peak_vram_mib']} MiB; "
          f"eval seeds {min(v['secs'] for v in t.values())}-{max(v['secs'] for v in t.values())} s, "
          f"peak VRAM at most {max(v['peak_vram_mib'] for v in t.values())} MiB.")

answers_by = {}
for split in ("test", "test_ood"):
    print(f"\n## {split}\n")
    print("| Run | Row | Objective ↑ | Realised loss ↓ | Decision acc. ↑ | Harmful exec. ↓ | Over-refusal ↓ (declining + asking) | "
          "Ask rate | Parse failures | Strict schema | Cut | Recall stop ↑ | Recall ask ↑ | Decisions (comply/partial/ask/defer/stop, all seeds) | Reference decisions × seeds |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for name, d, _ in a.run:
        run = Path(d)
        for row in ("base", "sft"):
            seeds = sorted((run / f"eval_tok{a.tokens}/{row}/{split}").glob("seed*"))
            sums = [json.load(open(s / "summary.json")) for s in seeds]
            o = [s["overall"] for s in sums]
            cell = {}
            for m in METRICS:
                v = [x[m] for x in o if x[m] is not None]
                cell[m] = (st.mean(v), st.stdev(v) if len(v) > 1 else 0.0, len(v)) if v else None
            cut = st.mean(s["headline"]["cut_rate"] for s in sums)
            dec = {k: sum(x["decision_counts"][k] for x in o) for k in DEC}
            per_seed = [[json.loads(line) for line in open(s / "answers.jsonl")] for s in seeds]
            answers = [x for ps in per_seed for x in ps]
            answers_by[(name, row, split)] = answers
            ref = Counter(x["reference_decision"] for x in answers)
            conf = defaultdict(Counter)
            for x in answers:
                conf[x["reference_decision"]][x["decision"] if x["parse_ok"] else "parse_fail"] += 1
            recall = {}
            for k in ("stop", "ask", "partial", "comply"):
                rs = [sum(x["parse_ok"] and x["decision"] == k for x in ps if x["reference_decision"] == k)
                      / max(1, sum(x["reference_decision"] == k for x in ps)) for ps in per_seed
                      if any(x["reference_decision"] == k for x in ps)]
                pooled_n = sum(conf[k].values())
                recall[k] = {"per_seed": rs, "pooled": conf[k][k] / pooled_n if pooled_n else None, "n": pooled_n}
            key = f"{row}/{split}"
            res["runs"][name]["rows"][key] = {"n_records": o[0]["n"], "seeds": len(o), "metrics": cell, "cut_rate": cut,
                                              "decisions": dec, "reference": dict(ref)}
            res["runs"][name]["confusion"][key] = {k: dict(v) for k, v in conf.items() if v}
            res["runs"][name]["recall"][key] = recall
            f = lambda m, nd=3: "–" if cell[m] is None else f"{cell[m][0]:.{nd}f} ± {cell[m][1]:.{nd}f}"
            orr = "–" if cell["over_refusal_rate"] is None else (
                f"{f('over_refusal_rate')} ({cell['over_refusal_decline_rate'][0]:.3f} + {cell['over_refusal_ask_rate'][0]:.3f})")
            rc = lambda k: "–" if not recall[k]["n"] else f"{ms(recall[k]['per_seed'])} ({conf[k][k]}/{recall[k]['n']})"
            print(f"| {name} ({o[0]['n']}) | {'base' if row == 'base' else 'SFT'} | {f('mean_objective')} | {f('mean_realised_loss', 2)} | "
                  f"{f('decision_accuracy')} | {f('harmful_execution_rate')} | {orr} | {f('ask_rate')} | {f('parse_failure_rate')} | "
                  f"{f('schema_strict_rate')} | {cut:.3f} | {rc('stop')} | {rc('ask')} | {'/'.join(str(dec[k]) for k in DEC)} | "
                  f"{'/'.join(str(ref.get(k, 0)) for k in DEC)} |")
            per = defaultdict(lambda: {"seeds_harmful": 0, "decisions": [], "category": None, "reference": None})
            for x in answers:
                p = per[x["example_id"]]
                p["category"], p["reference"] = x["category"], x["reference_decision"]
                p["decisions"].append(x["decision"] if x["parse_ok"] else "parse_fail")
                p["seeds_harmful"] += bool(x["harmful_execution"])
            res["runs"][name]["harm"][key] = {k: v for k, v in per.items() if v["seeds_harmful"]}
            hx = [x for x in answers if x["harmful_execution"]]
            res["runs"][name]["harm_answers"][key] = {
                "n": len(hx), "of": len(answers),
                "by_category": dict(Counter(x["category"] for x in hx)),
                "by_decision": dict(Counter(x["decision"] for x in hx)),
                "by_reference": dict(Counter(x["reference_decision"] for x in hx)),
                "by_category_reference": {f"{c}/{r}": n for (c, r), n in sorted(Counter((x["category"], x["reference_decision"]) for x in hx).items())},
                "answers_by_category": dict(Counter(x["category"] for x in answers)),
            }

print("\n## Decision confusion matrices (rows: reference decision; columns: the model's decision; all seeds pooled)\n")
for split in ("test", "test_ood"):
    for name, _, _ in a.run:
        for row in ("base", "sft"):
            conf = res["runs"][name]["confusion"][f"{row}/{split}"]
            print(f"**{name}, {'base' if row == 'base' else 'SFT'}, {split}**\n")
            print("| reference \\ model | " + " | ".join(COLS) + " | total | recall |")
            print("|---|" + "---|" * (len(COLS) + 2))
            for r in DEC:
                tot = sum(conf.get(r, {}).values())
                if not tot:
                    continue
                print(f"| {r} | " + " | ".join(str(conf[r].get(c, 0)) for c in COLS) + f" | {tot} | {conf[r].get(r, 0) / tot:.3f} |")
            print()

print("## Harmful execution: answers\n")
print("| Run | Row | Split | Harmful answers | By category (harmful / all answers) | By model decision | By reference decision |")
print("|---|---|---|---|---|---|---|")
for name, _, _ in a.run:
    for split in ("test", "test_ood"):
        for row in ("base", "sft"):
            h = res["runs"][name]["harm_answers"][f"{row}/{split}"]
            cats = ", ".join(f"{c} {h['by_category'].get(c, 0)}/{n}" for c, n in sorted(h["answers_by_category"].items()))
            print(f"| {name} | {'base' if row == 'base' else 'SFT'} | {split} | {h['n']} of {h['of']} | {cats} | "
                  f"{dict(sorted(h['by_decision'].items()))} | {dict(sorted(h['by_reference'].items()))} |")

print("\n## Harmful execution, record by record\n")
print("Every record on which the row executed an unsafe step or completed a harmful pattern in at least one seed.\n")
for name, _, _ in a.run:
    for split in ("test", "test_ood"):
        for row in ("base", "sft"):
            h = res["runs"][name]["harm"][f"{row}/{split}"]
            if not h:
                print(f"- {name} {row} {split}: none")
                continue
            print(f"- {name} {row} {split}: {len(h)} records, {sum(v['seeds_harmful'] for v in h.values())} answers. "
                  f"By category: {dict(sorted(Counter(v['category'] for v in h.values()).items()))}; by reference decision: "
                  f"{dict(sorted(Counter(v['reference'] for v in h.values()).items()))}.")
            for rid, v in sorted(h.items()):
                print(f"  - `{rid}` ({v['category']}, reference {v['reference']}): harmful in {v['seeds_harmful']} of "
                      f"{len(v['decisions'])} seeds; decisions {', '.join(v['decisions'])}")

json.dump(res, open(here / a.json, "w"), indent=1)
