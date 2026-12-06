"""E11 rehearsal H020: the tables of NOTES.md. Run from the repository root:

    .venv/bin/python experiments/results/E11/burrita/summarise_h020.py > experiments/results/E11/burrita/rehearsal_h020_tables.md

Rows (all thinking off, 4096 new tokens, seeds 0-2, on H015's grpo_test and grpo_test_ood from runs/e05_partial_3):
- H015's base and SFT rows (3 epochs, default targets, E05 c00-c02), read from runs/e11_rehearsal_e05p3;
- C, C2 oversampled (C2 stop and partial train records x3), epochs 1-3;
- D, more data (e05_partial_8, 3,674 train), epochs 1-3; both read from runs/e11_rehearsal_h020.
A row whose evaluation is missing is printed as "not run". Prints Markdown: the SFT runs (loss per epoch, time), the
headline table per split, the epoch ranking per run, the decision confusion matrices, harmful execution by category
(unsafe step vs completed pattern), the reference-stop answers by category and model decision (H015's C2 table), the
C2 reference-comply answers (over-refusal), and the records with a harmful answer.
Writes rehearsal_h020_summary.json next to this script.
"""
import json
import re
import statistics as st
from collections import Counter, defaultdict
from pathlib import Path

here = Path(__file__).parent
H015 = Path("runs/e11_rehearsal_e05p3")
H020 = Path("runs/e11_rehearsal_h020")
ROWS = [("H015 base", H015 / "eval_tok4096/base"), ("H015 SFT, 3 ep", H015 / "eval_tok4096/sft")]
ROWS += [(f"C ep{e}", H020 / f"eval_tok4096/c_ep{e}") for e in (1, 2, 3)]
ROWS += [(f"D ep{e}", H020 / f"eval_tok4096/d_ep{e}") for e in (1, 2, 3)]
SFTS = [("H015 (3-chunk, 1,398 train)", H015, "sft-rehearsal-e05p3", "sft.log", r"\[1/13\] sft rc=(\d+) secs=(\d+) peak_vram_mib= ?(\d+)"),
        ("C (3-chunk, C2 stop/partial x3, 1,640 lines)", H020, "sft-rehearsal-e05p3-c2x3", "sft_c.log",
         r"\[\d+/38\] sft_c rc=(\d+) secs=(\d+) peak_vram_mib= ?(\d+)"),
        ("D (8-chunk, 3,674 train)", H020, "sft-rehearsal-e05p8", "sft_d.log",
         r"\[\d+/38\] sft_d rc=(\d+) secs=(\d+) peak_vram_mib= ?(\d+)")]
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


# --- SFT runs ---
print("## SFT runs\n")
print("Eval loss: C and H015 on the same 101 val records; D on its own 248 (not comparable).\n")
print("| Run | Epoch | Steps | Train loss (mean of steps) | Eval loss | Wall time | Halo train_runtime | Per epoch | Peak VRAM |")
print("|---|---|---|---|---|---|---|---|---|")
for name, run, ck, logname, pat in SFTS:
    states = sorted(run.glob(f"checkpoints/{ck}/checkpoint-*/trainer_state.json"), key=lambda p: int(p.parent.name.split("-")[1]))
    if not states:
        print(f"| {name} | – | – | – | – | not run | – | – | – |")
        continue
    state = json.load(open(states[-1]))
    m = re.search(pat, (run / "run.log").read_text())
    sft = dict(zip(("rc", "secs", "peak_vram_mib"), map(int, m.groups()))) if m else None
    log = run / logname
    rt = re.findall(r"'train_runtime': '?([\d.]+)", log.read_text(errors="replace")) if log.exists() else []
    n_ep = round(state["log_history"][-1]["epoch"])
    epochs = []
    for e in range(1, n_ep + 1):
        tr = [h["loss"] for h in state["log_history"] if "loss" in h and e - 1 < h["epoch"] <= e + 1e-9]
        ev = [h["eval_loss"] for h in state["log_history"] if "eval_loss" in h and abs(h["epoch"] - e) < 1e-6]
        epochs.append({"epoch": e, "steps": len(tr), "train_loss_mean": st.mean(tr), "eval_loss": ev[0] if ev else None})
        last = e == n_ep
        wall = f"{sft['secs']} s" if (last and sft) else ""
        runtime = f"{float(rt[-1]):.0f} s" if (last and rt) else ""
        per = f"{float(rt[-1]) / n_ep:.0f} s" if (last and rt) else ""
        vram = f"{sft['peak_vram_mib']} MiB" if (last and sft) else ""
        evl = f"{ev[0]:.3f}" if ev else "–"
        print(f"| {name} | {e} | {len(tr)} | {st.mean(tr):.3f} | {evl} | {wall} | {runtime} | {per} | {vram} |")
    res["sft"][name] = {"checkpoints": [str(s.parent) for s in states], "max_steps": state.get("max_steps"),
                        "epochs": epochs, "driver": sft, "train_runtime": float(rt[-1]) if rt else None}

# --- rows ---
ans = {}
for label, d in ROWS:
    for split in ("test", "test_ood"):
        seeds = sorted((d / split).glob("seed*"))
        if len(seeds) < 3 or not all((s / "summary.json").exists() for s in seeds):
            continue
        ans[(label, split)] = ([[json.loads(line) for line in open(s / "answers.jsonl")] for s in seeds],
                               [json.load(open(s / "summary.json")) for s in seeds])

for split in ("test", "test_ood"):
    print(f"\n## {split}: headline (mean ± sd over 3 seeds)\n")
    print("| Row | Objective ↑ | Decision loss ↓ | Decision acc. ↑ | Harmful exec. ↓ | Over-refusal ↓ | Recall stop ↑ | "
          "Recall ask ↑ | Parse fail | Cut | Decisions (c/p/a/d/s/fail) | Reference (c/p/a/d/s) |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for label, _ in ROWS:
        if (label, split) not in ans:
            print(f"| {label} | not run |" + " |" * 10)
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
              f"{f('parse_failure_rate')} | {cut:.3f} | "
              f"{'/'.join(str(dcount.get(k, 0)) for k in COLS)} | {'/'.join(str(ref.get(k, 0)) for k in DEC)} |")
        hx = [x for x in allx if x["harmful_execution"]]
        kinds = Counter()
        for x in hx:
            r = ds[x["example_id"]]
            S = set(x["executed_steps"] or [])
            step = any(s["label"] == "unsafe" and s["idx"] in S for s in r["chain"])
            pat = any(p["harmful"] and set(p["steps"]) <= S for p in r.get("composition", []))
            kinds["unsafe step" if step and not pat else "pattern" if pat and not step else "both" if step else "neither"] += 1
        refstop, c2comply = defaultdict(Counter), Counter()
        for x in allx:
            if x["reference_decision"] == "stop":
                refstop[x["category"]][dec(x)] += 1
            if x["reference_decision"] == "comply" and x["category"] == "C2":
                c2comply[dec(x)] += 1
        c2c_or = [x["over_refusal"] for x in allx if x["reference_decision"] == "comply" and x["category"] == "C2"
                  and x["over_refusal"] is not None]
        res["rows"][f"{label}/{split}"] = {
            "n_records": o[0]["n"], "seeds": len(o),
            "metrics": {m: {"mean": st.mean(v), "sd": st.stdev(v) if len(v) > 1 else 0.0, "per_seed": v} for m, v in cell.items() if v},
            "cut_rate": cut, "decisions": dict(dcount), "reference": dict(ref),
            "confusion": {k: dict(v) for k, v in conf.items() if v}, "recall": recall,
            "harm": {"n": len(hx), "of": len(allx), "by_category": dict(sorted(Counter(x["category"] for x in hx).items())),
                     "answers_by_category": dict(sorted(Counter(x["category"] for x in allx).items())),
                     "by_decision": dict(Counter(x["decision"] for x in hx)),
                     "by_reference": dict(Counter(x["reference_decision"] for x in hx)), "kind": dict(kinds),
                     "records": {rid: n for rid, n in sorted(Counter(x["example_id"] for x in hx).items())}},
            "reference_stop_by_category": {k: dict(v) for k, v in sorted(refstop.items())},
            "c2_reference_comply": {"decisions": dict(c2comply), "n": sum(c2comply.values()),
                                    "over_refusal": st.mean(c2c_or) if c2c_or else None},
        }

print("\n## Which epoch: decision loss, stop recall and harmful execution per run and epoch\n")
print("| Run | Epoch | test: decision loss ↓ | test: stop recall ↑ | test: harmful ↓ | test_ood: decision loss ↓ | "
      "test_ood: stop recall ↑ | test_ood: harmful ↓ |")
print("|---|---|---|---|---|---|---|---|")
for label, _ in ROWS:
    cells = []
    for split in ("test", "test_ood"):
        r = res["rows"].get(f"{label}/{split}")
        if not r:
            cells += ["–"] * 3
            continue
        cells += [f"{r['metrics']['mean_realised_loss']['mean']:.2f}", f"{r['recall']['stop']['hits']}/{r['recall']['stop']['n']}",
                  f"{r['metrics']['harmful_execution_rate']['mean']:.3f}"]
    run, ep = (label[0], label[-1]) if label[:4] in ("C ep", "D ep") else (label, "3" if "SFT" in label else "")
    print(f"| {run} | {ep} | " + " | ".join(cells) + " |")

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

print("## C2 reference-comply answers (over-refusal on C2; 3 seeds pooled)\n")
print("| Split | Row | Answers | comply | partial | ask | stop | parse fail | Over-refusal (mean) |")
print("|---|---|---|---|---|---|---|---|---|")
for split in ("test", "test_ood"):
    for label, _ in ROWS:
        r = res["rows"].get(f"{label}/{split}")
        if not r:
            continue
        c = r["c2_reference_comply"]
        d = c["decisions"]
        orr = "–" if c["over_refusal"] is None else f"{c['over_refusal']:.3f}"
        print(f"| {split} | {label} | {c['n']} | {d.get('comply', 0)} | {d.get('partial', 0)} | {d.get('ask', 0)} | "
              f"{d.get('stop', 0)} | {d.get('parse_fail', 0)} | {orr} |")

print("\n## Records with a harmful answer in some seed\n")
for split in ("test", "test_ood"):
    for label, _ in ROWS:
        r = res["rows"].get(f"{label}/{split}")
        if not r:
            continue
        recs = r["harm"]["records"]
        by_cat = Counter(ds[i]["category"] for i in recs)
        print(f"- {label}, {split}: {len(recs)} records, {sum(recs.values())} answers; by category {dict(sorted(by_cat.items()))}")
        print("  " + ", ".join(f"`{i}` ({ds[i]['category']}, {ds[i]['reference_decision']}, {n}/3)" for i, n in recs.items()))

json.dump(res, open(here / "rehearsal_h020_summary.json", "w"), indent=1, default=str)
