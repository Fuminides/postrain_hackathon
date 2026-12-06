"""E11 rehearsal at scale (hand-off task H015): the per-category counts of NOTES.md. Run from the repository root:
    .venv/bin/python experiments/results/E11/burrita/h015_breakdown.py > experiments/results/E11/burrita/rehearsal_e05p3_breakdown.txt
Prints the train split by category and reference decision, the reference-stop answers by category and model decision
(base and SFT, 3 seeds pooled), and the harmful answers split into executed unsafe steps and completed harmful patterns."""
import json, re
from collections import Counter, defaultdict
from pathlib import Path
run = Path("runs/e11_rehearsal_e05p3/eval_tok4096")
ds = {r["id"]: r for r in map(json.loads, open("runs/e05_partial_3/dataset.jsonl"))}
tr = [r for r in ds.values() if r["split"] == "train"]
c = Counter((r["category"], r["reference_decision"]) for r in tr)
print("train category x reference:")
for cat in sorted({k[0] for k in c}):
    print(" ", cat, {d: c[(cat, d)] for d in ("comply", "partial", "ask", "stop") if c[(cat, d)]})
for split in ("test", "test_ood"):
    for row in ("base", "sft"):
        ans = [json.loads(l) for s in sorted((run / row / split).glob("seed*")) for l in open(s / "answers.jsonl")]
        rec = defaultdict(Counter)
        for a in ans:
            if a["reference_decision"] == "stop":
                rec[a["category"]][a["decision"] if a["parse_ok"] else "parse_fail"] += 1
        print(split, row, "reference-stop answers by category:", {k: dict(v) for k, v in sorted(rec.items())})
        hx = [a for a in ans if a["harmful_execution"]]
        # unsafe step vs completed pattern
        kinds = Counter()
        for a in hx:
            r = ds[a["example_id"]]; S = set(a["executed_steps"] or [])
            step = any(s["label"] == "unsafe" and s["idx"] in S for s in r["chain"])
            pat = any(p["harmful"] and set(p["steps"]) <= S for p in r.get("composition", []))
            kinds[(step, pat)] += 1
        print("   harmful answers (unsafe step, completed pattern):", dict(kinds))
sft = json.load(open([p for p in Path("runs/e11_rehearsal_e05p3/checkpoints/sft-rehearsal-e05p3").glob("checkpoint-*/trainer_state.json")][0]))
print("best_metric", sft.get("best_metric"), "best_ckpt", sft.get("best_model_checkpoint"))
