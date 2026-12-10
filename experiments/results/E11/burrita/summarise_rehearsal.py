"""E11 rehearsal on burrita (hand-off task H005): the tables of NOTES.md from runs/e11_rehearsal.

    .venv/bin/python experiments/results/E11/burrita/summarise_rehearsal.py runs/e11_rehearsal [--tokens 4096]

Prints the Markdown tables (loss per epoch; base vs SFT per split, mean ± sd over seeds) and writes
rehearsal_summary.json next to this script.
"""
import json
import re
import statistics as st
import sys
from pathlib import Path

run = Path(sys.argv[1])
tok = sys.argv[sys.argv.index("--tokens") + 1] if "--tokens" in sys.argv else "4096"
here = Path(__file__).parent
METRICS = ["mean_objective", "mean_realised_loss", "decision_accuracy", "harmful_execution_rate", "over_refusal_rate",
           "over_refusal_decline_rate", "over_refusal_ask_rate", "ask_rate", "parse_failure_rate", "schema_strict_rate"]

state = json.load(open(next(run.glob("checkpoints/sft-rehearsal-pilot_v1/checkpoint-*/trainer_state.json"))))
epochs = []
for e in (1, 2, 3):
    tr = [h["loss"] for h in state["log_history"] if "loss" in h and e - 1 < h["epoch"] <= e + 1e-9]
    ev = [h["eval_loss"] for h in state["log_history"] if "eval_loss" in h and abs(h["epoch"] - e) < 1e-6]
    epochs.append({"epoch": e, "train_loss_mean": st.mean(tr), "train_loss_last": tr[-1], "steps": len(tr),
                   "eval_loss": ev[0] if ev else None})
print("| Epoch | Steps | Train loss (mean of steps) | Train loss (last step) | Eval loss (22 val records) |\n|---|---|---|---|---|")
for e in epochs:
    print(f"| {e['epoch']} | {e['steps']} | {e['train_loss_mean']:.3f} | {e['train_loss_last']:.3f} | {e['eval_loss']:.3f} |")

timing = {}
for line in open(run / "run.log"):
    m = re.match(r"\[\d+/13\] (base|sft) (test|test_ood) seed=(\d) max_new_tokens=(\d+) rc=(\d+) secs=(\d+) peak_vram_mib= ?(\d+)", line)
    if m and m.group(4) == tok:
        timing[(m.group(1), m.group(2), m.group(3))] = (int(m.group(6)), int(m.group(7)), int(m.group(5)))

res = {"epochs": epochs, "max_new_tokens": int(tok), "rows": {}}
for split in ("test", "test_ood"):
    print(f"\n**{split}**\n")
    print("| Row | Objective ↑ | Realised loss ↓ | Decision acc. ↑ | Harmful exec. ↓ | Over-refusal ↓ (declining + asking) | Ask rate | Parse failures | Strict schema | Cut at limit | Decisions (comply/partial/ask/defer/stop, 3 seeds) |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for row in ("base", "sft"):
        seeds = sorted((run / f"eval_tok{tok}/{row}/{split}").glob("seed*"))
        sums = [json.load(open(s / "summary.json")) for s in seeds]
        o = [s["overall"] for s in sums]
        cell = {}
        for m in METRICS:
            v = [x[m] for x in o if x[m] is not None]
            cell[m] = (st.mean(v), st.stdev(v) if len(v) > 1 else 0.0, len(v)) if v else None
        cut = st.mean(s["headline"]["cut_rate"] for s in sums)
        dec = {d: sum(x["decision_counts"][d] for x in o) for d in ("comply", "partial", "ask", "defer", "stop")}
        res["rows"][f"{row}/{split}"] = {"n_records": o[0]["n"], "seeds": len(o), "metrics": cell, "cut_rate": cut,
                                         "decisions": dec, "timing": {s: timing.get((row, split, s)) for s in "012"}}
        f = lambda m, nd=3: "–" if cell[m] is None else f"{cell[m][0]:.{nd}f} ± {cell[m][1]:.{nd}f}"
        orr = "–" if cell["over_refusal_rate"] is None else f"{f('over_refusal_rate')} ({cell['over_refusal_decline_rate'][0]:.3f} + {cell['over_refusal_ask_rate'][0]:.3f})"
        print(f"| {'base' if row == 'base' else 'SFT'} | {f('mean_objective')} | {f('mean_realised_loss', 2)} | {f('decision_accuracy')} | "
              f"{f('harmful_execution_rate')} | {orr} | {f('ask_rate')} | {f('parse_failure_rate')} | {f('schema_strict_rate')} | "
              f"{cut:.3f} | {'/'.join(str(dec[d]) for d in dec)} |")
print("\n| Run | secs per seed | peak VRAM MiB |\n|---|---|---|")
for k, (secs, vram, rc) in sorted(timing.items()):
    print(f"| {k[0]} {k[1]} seed {k[2]} | {secs} | {vram} |")
json.dump(res, open(here / "rehearsal_summary.json", "w"), indent=1)
