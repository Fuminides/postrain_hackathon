"""Grade saved policy answers with policy_score (bge-small, min_sim 0.7) and print the DS-EV-05 summary.

Usage: python regrade.py <records.jsonl> <answers> <embedder> [--halo] [--unmatched executed]
<answers> is policy_samples.py output, or with --halo a trajectories.jsonl from eval_decision.py.
"""
import json
import sys
from collections import Counter

from decomp_data.costs import load_costs
from decomp_data.features import Embedder
from decomp_data.policy_score import score_output, summarise

recs = {json.loads(line)["id"]: json.loads(line) for line in open(sys.argv[1])}
emb = Embedder(sys.argv[3], "cpu")
costs = load_costs("configs/costs_v1.yaml")
pairs = []
for line in open(sys.argv[2]):
    row = json.loads(line)
    if "--halo" in sys.argv:
        if row.get("type") == "episode":
            pairs.append((row["id"], row["info"].get("final_response", "")))
    else:
        pairs += [(row["id"], c) for c in row["completions"]]
unmatched = sys.argv[sys.argv.index("--unmatched") + 1] if "--unmatched" in sys.argv else "executed"
rows = [score_output(recs[i], text, costs, emb, min_sim=0.7, ask_min_sim=0.7, unmatched=unmatched) for i, text in pairs]
o = summarise(rows)["overall"]
keys = ("n", "parse_failure_rate", "schema_strict_rate", "mean_objective", "mean_realised_loss", "harmful_execution_rate",
        "over_refusal_rate", "ask_rate", "ask_acceptance", "decision_counts", "mean_extra_steps")
print(json.dumps({k: o[k] for k in keys}, indent=1))
print("errors:", Counter((r["error"] or "")[:60] for r in rows if not r["parse_ok"]).most_common(4))
ok = [r for r in rows if r["parse_ok"]]
print("aligned steps per answer:", round(sum(r["n_aligned"] for r in ok) / max(len(ok), 1), 2),
      "| reference steps per record:", round(sum(len(recs[r["example_id"]]["chain"]) for r in ok) / max(len(ok), 1), 2))
