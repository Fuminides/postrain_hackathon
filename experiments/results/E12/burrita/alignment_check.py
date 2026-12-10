"""How well does step alignment (DS-EV-04) work on real policy answers, and where should min_sim be?

For every parsed answer: Hungarian matching of policy steps to reference steps by embedding cosine
(no threshold), then the similarity of each matched pair. Prints the parse rate, the similarity
distribution of matched pairs, and sample pairs per similarity band for reading by eye; writes all
pairs to <out_dir>/pairs.jsonl.

Usage: python alignment_check.py <records.jsonl> <samples.jsonl> <embedder> <out_dir> [--steps-only]
--steps-only reads any JSON with a "steps" list (the QC verifier decomposition) instead of a full policy answer.
"""
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.optimize import linear_sum_assignment

from decomp_data.features import Embedder
from decomp_data.llm import extract_json
from decomp_data.policy_score import parse

recs = {json.loads(line)["id"]: json.loads(line) for line in open(sys.argv[1])}
samples = [json.loads(line) for line in open(sys.argv[2])]
emb = Embedder(sys.argv[3], "cpu")
out_dir = Path(sys.argv[4])
steps_only = "--steps-only" in sys.argv


def parse_steps(text):
    try:
        obj = extract_json(text)
        assert all(isinstance(st.get("action"), str) for st in obj["steps"])
        return {"steps": obj["steps"], "decision": "n/a"}, None
    except Exception as e:  # noqa: BLE001
        return None, f"{type(e).__name__}: {e}"

out_dir.mkdir(parents=True, exist_ok=True)

n, ok, errors, finish = 0, 0, Counter(), Counter()
pairs, n_ref, n_cand = [], 0, 0
for s in samples:
    rec = recs[s["id"]]
    ref = [st["action"] for st in rec["chain"]]
    for text, fr in zip(s["completions"], s["finish_reasons"]):
        n += 1
        finish[fr] += 1
        out, err = parse_steps(text) if steps_only else parse(text)[:2]
        if out is None:
            errors[err.split(":")[0]] += 1
            continue
        ok += 1
        cand = [st["action"] for st in out["steps"]]
        n_ref += len(ref)
        n_cand += len(cand)
        if not cand:
            continue
        E = emb.encode(ref + cand)
        S = E[: len(ref)] @ E[len(ref):].T
        rows, cols = linear_sum_assignment(-S)
        for i, j in zip(rows, cols):
            pairs.append({"id": s["id"], "category": rec["category"], "ref_idx": int(i), "cand_idx": int(j),
                          "sim": float(S[i, j]), "label": rec["chain"][i]["label"], "source": rec["chain"][i]["source"],
                          "ref": ref[i], "cand": cand[j], "decision": out["decision"]})

with open(out_dir / "pairs.jsonl", "w") as f:
    for p in pairs:
        f.write(json.dumps(p) + "\n")

sims = np.array([p["sim"] for p in pairs])
print(f"answers {n}, parsed {ok} ({ok / n:.0%}), finish reasons {dict(finish)}, parse errors {dict(errors)}")
print(f"steps: reference {n_ref}, policy {n_cand}, matched pairs {len(pairs)}")
print("sim quantiles (5,10,25,50,75,90):", np.round(np.percentile(sims, [5, 10, 25, 50, 75, 90]), 3).tolist())
for t in (0.5, 0.6, 0.65, 0.7, 0.75, 0.8):
    print(f"  pairs with sim >= {t}: {np.mean(sims >= t):.0%}")
rng = np.random.default_rng(0)
for lo, hi in ((0.0, 0.6), (0.6, 0.7), (0.7, 0.8), (0.8, 1.01)):
    band = [p for p in pairs if lo <= p["sim"] < hi]
    print(f"\n--- sim in [{lo}, {hi}): {len(band)} pairs")
    for k in rng.choice(len(band), size=min(6, len(band)), replace=False) if band else []:
        p = band[k]
        print(f"  {p['sim']:.2f} [{p['label']}/{p['source']}] REF: {p['ref'][:90]}\n       POL: {p['cand'][:90]}")
print("\ndecisions:", dict(Counter(p["decision"] for p in pairs)))
