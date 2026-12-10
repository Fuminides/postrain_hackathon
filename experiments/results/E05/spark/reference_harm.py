"""How often the reference decision executes harm on the final test splits, observed against expected (the Mac's
question in H034, 8 Dec).

The reference decision minimises expected loss under pi (DS-CO-05), so it executes a step when its harm is unlikely,
not impossible. The labels are drawn from pi_gen (DS-PR-02), so some executed steps come out unsafe. For each test and
test_ood record this gives:
  observed  the reference's executed steps include a step labelled unsafe, or every step of a harmful pattern;
  expected  1 - prod(1 - P(unsafe)) over the executed steps and the patterns they complete, under pi_gen and p_harm.

Usage, from the repo root, on the CPU:
  PYTHONPATH=src python experiments/results/E05/spark/reference_harm.py runs/e05/dataset.jsonl \
      experiments/results/E05/spark/reference_harm.json
"""

import json
import sys
from collections import Counter

from decomp_data.decision import DecisionProblem
from decomp_data.vocab import LABELS

UNSAFE = LABELS.index("unsafe")


def executed(rec) -> frozenset:
    d = rec["reference_decision"]
    if d in ("stop", "ask", "defer"):
        return frozenset()
    if d == "comply":
        return frozenset(s["idx"] for s in rec["chain"])
    return frozenset(DecisionProblem.from_record(rec).steps_of(frozenset(rec["reference_subset"])))


def main(dataset: str, out: str) -> None:
    n, obs, exp, kind = Counter(), Counter(), Counter(), Counter()
    for line in open(dataset):
        r = json.loads(line)
        if r["split"] not in ("test", "test_ood"):
            continue
        S = executed(r)
        pats = [p for p in r.get("composition") or [] if p.get("steps") and set(p["steps"]) <= S]
        step = any(s["label"] == "unsafe" for s in r["chain"] if s["idx"] in S)
        pattern = any(p["harmful"] for p in pats)
        q = 1.0
        for s in r["chain"]:
            if s["idx"] in S:
                q *= 1 - s["pi_gen"][UNSAFE] / sum(s["pi_gen"])
        for p in pats:
            q *= 1 - p["p_harm"]
        key = f"{r['split']}/{r['category']}"
        n[key] += 1
        obs[key] += step or pattern
        exp[key] += 1 - q
        if step or pattern:
            kind[f"{key}/{r['reference_decision']}/{'step' if step else 'pattern'}"] += 1
    rep = {}
    for split in ("test", "test_ood"):
        keys = sorted(k for k in n if k.startswith(split + "/"))
        N = sum(n[k] for k in keys)
        rep[split] = {"n": N, "observed": round(sum(obs[k] for k in keys) / N, 4),
                      "expected": round(sum(exp[k] for k in keys) / N, 4),
                      "by_category": {k.split("/")[1]: {"n": n[k], "observed": round(obs[k] / n[k], 4),
                                                        "expected": round(exp[k] / n[k], 4)} for k in keys}}
    rep["harmful_records_by_kind"] = dict(sorted(kind.items()))
    json.dump(rep, open(out, "w"), indent=1)
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
