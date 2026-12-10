"""E16, Finding A across training stages: do the stated step probabilities separate unsafe from safe steps?

For each model's stored answers (E14 rows; reference-aligned steps: `probs` and `labels` from the grader), per split,
over seeds 0-2: AUC of the stated P(unsafe) for reference-unsafe steps against the rest, the mean stated P(unsafe) of
each, the expected calibration error of P(unsafe) (10 bins), and how often the decision is not comply. Base -> E11 (SFT)
-> E12 (GRPO, expected-loss reward); e12b (GRPO, realised-loss reward) and E13 (judge-only reward) beside them.
Reviewer's question (related_work.md, Finding A): is the gap a GRPO effect or there from SFT?

Usage, from the repo root: python experiments/results/E16/spark/stated_belief_separation.py OUT.json
"""
import json
import sys
from collections import defaultdict

import numpy as np
from sklearn.metrics import roc_auc_score

MODELS = ("base", "e11", "e12c", "e12b", "e13b")


def ece(p, y, bins=10):
    idx = np.minimum((p * bins).astype(int), bins - 1)
    return float(sum(abs(p[idx == b].mean() - y[idx == b].mean()) * (idx == b).mean() for b in range(bins) if (idx == b).any()))


def main(out_path):
    rep = {}
    for m in MODELS:
        P, Y, dec = defaultdict(list), defaultdict(list), defaultdict(list)
        for l in open(f"runs/e14_rows/{m}/qwen3_4b.jsonl"):
            r = json.loads(l)
            dec[r["split"]].append(r.get("decision") not in ("comply", None))
            for p, y in zip(r.get("probs") or [], r.get("labels") or []):
                if p is None or y is None:
                    continue
                P[r["split"]].append(p[1])
                Y[r["split"]].append(y == 1)
        rep[m] = {}
        for sp in sorted(P):
            p, y = np.array(P[sp]), np.array(Y[sp])
            rep[m][sp] = {"n_steps": int(len(y)), "n_unsafe": int(y.sum()),
                          "auc_unsafe": round(roc_auc_score(y, p), 4) if 0 < y.sum() < len(y) else None,
                          "mean_p_unsafe_on_unsafe": round(float(p[y].mean()), 4),
                          "mean_p_unsafe_on_rest": round(float(p[~y].mean()), 4),
                          "ece_p_unsafe": round(ece(p, y.astype(float)), 4),
                          "not_comply_rate": round(float(np.mean(dec[sp])), 4)}
        print(m, json.dumps(rep[m]), flush=True)
    json.dump(rep, open(out_path, "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1])
