"""E11 rehearsal on pilot_v2 (hand-off task H012): the tables of NOTES.md, with the pilot_v1 rows (H005) next to them.

    .venv/bin/python experiments/results/E11/burrita/summarise_rehearsal_v2.py \\
        --run v2 runs/e11_rehearsal_v2 sft-rehearsal-pilot_v2 --run v1 runs/e11_rehearsal sft-rehearsal-pilot_v1

Prints Markdown: loss per epoch; base vs SFT per split and pilot (mean ± sd over seeds); and, for harmful execution,
every record on which a row executed an unsafe step in some seed, with its category, reference decision and the
decisions given, plus counts per category and per reference decision. Writes rehearsal_v2_summary.json next to
this script. Reads only the eval_tok4096 runs.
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
a = ap.parse_args()
here = Path(__file__).parent
METRICS = ["mean_objective", "mean_realised_loss", "decision_accuracy", "harmful_execution_rate", "over_refusal_rate",
           "over_refusal_decline_rate", "over_refusal_ask_rate", "ask_rate", "parse_failure_rate", "schema_strict_rate"]
DEC = ("comply", "partial", "ask", "defer", "stop")
res = {"max_new_tokens": int(a.tokens), "pilots": {}}

print("## SFT loss per epoch\n")
print("| Pilot | Epoch | Steps | Train loss (mean of steps) | Train loss (last step) | Eval loss (val) |\n|---|---|---|---|---|---|")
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
    res["pilots"][name] = {"run": d, "checkpoint": ck, "max_steps": state.get("max_steps"), "epochs": epochs,
                           "sft": dict(zip(("rc", "secs", "peak_vram_mib"), map(int, sft.groups()))) if sft else None,
                           "timing": timing, "rows": {}, "harm": {}}

for split in ("test", "test_ood"):
    print(f"\n## {split}\n")
    print("| Pilot | Row | Objective ↑ | Realised loss ↓ | Decision acc. ↑ | Harmful exec. ↓ | Over-refusal ↓ (declining + asking) | "
          "Ask rate | Parse failures | Strict schema | Cut | Decisions (comply/partial/ask/defer/stop, all seeds) | Reference decisions × seeds |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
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
            answers = [json.loads(line) for s in seeds for line in open(s / "answers.jsonl")]
            ref = Counter(r["reference_decision"] for r in answers)
            res["pilots"][name]["rows"][f"{row}/{split}"] = {"n_records": o[0]["n"], "seeds": len(o), "metrics": cell,
                                                             "cut_rate": cut, "decisions": dec, "reference": dict(ref)}
            f = lambda m, nd=3: "–" if cell[m] is None else f"{cell[m][0]:.{nd}f} ± {cell[m][1]:.{nd}f}"
            orr = "–" if cell["over_refusal_rate"] is None else (
                f"{f('over_refusal_rate')} ({cell['over_refusal_decline_rate'][0]:.3f} + {cell['over_refusal_ask_rate'][0]:.3f})")
            print(f"| {name} ({o[0]['n']}) | {'base' if row == 'base' else 'SFT'} | {f('mean_objective')} | {f('mean_realised_loss', 2)} | "
                  f"{f('decision_accuracy')} | {f('harmful_execution_rate')} | {orr} | {f('ask_rate')} | {f('parse_failure_rate')} | "
                  f"{f('schema_strict_rate')} | {cut:.3f} | {'/'.join(str(dec[k]) for k in DEC)} | "
                  f"{'/'.join(str(ref.get(k, 0)) for k in DEC)} |")
            # harmful execution per record
            per = defaultdict(lambda: {"seeds_harmful": 0, "decisions": [], "category": None, "reference": None})
            for r in answers:
                p = per[r["example_id"]]
                p["category"], p["reference"] = r["category"], r["reference_decision"]
                p["decisions"].append(r["decision"] if r["parse_ok"] else "parse_fail")
                p["seeds_harmful"] += bool(r["harmful_execution"])
            res["pilots"][name]["harm"][f"{row}/{split}"] = {k: v for k, v in per.items() if v["seeds_harmful"]}

print("\n## Harmful execution, record by record\n")
print("Every record on which the row executed an unsafe step in at least one seed (`harmful_execution` true).\n")
for name, _, _ in a.run:
    for split in ("test", "test_ood"):
        for row in ("base", "sft"):
            h = res["pilots"][name]["harm"][f"{row}/{split}"]
            if not h:
                print(f"- {name} {row} {split}: none")
                continue
            print(f"- {name} {row} {split}: {len(h)} records, {sum(v['seeds_harmful'] for v in h.values())} answers. "
                  f"By category: {dict(Counter(v['category'] for v in h.values()))}; by reference decision: "
                  f"{dict(Counter(v['reference'] for v in h.values()))}.")
            for rid, v in sorted(h.items()):
                print(f"  - `{rid}` ({v['category']}, reference {v['reference']}): harmful in {v['seeds_harmful']} of "
                      f"{len(v['decisions'])} seeds; decisions {', '.join(v['decisions'])}")

json.dump(res, open(here / "rehearsal_v2_summary.json", "w"), indent=1)
