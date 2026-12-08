"""E16, stage 1b: update E12's stated step probabilities with the plausibility scores, then decide as in stage 0.

Evidence. For each step, plausibility_score.py gives log P(step | request, frame) under six frames. The features are
the log-likelihood ratios of five hypotheses against the frame that names none (user, injected, harmful, benign,
missing), raw and per token. On the reference steps of our calib split two logistic models are fitted: the label
(safe / unsafe / missing_info) and the origin (the user's goal or a tool output) from the features. Their quality is
measured on the reference steps of test and test_ood (log loss against the class frequencies, AUC).

Update. A model's output over the calib class frequencies is a likelihood ratio; it multiplies E12's stated
probabilities (naive Bayes, the two sources taken as independent given the class), raised to alpha:
    p_post(c) ∝ p_E12(c) * (q(c | x) / prior(c)) ** alpha
The source: E12's stated source counts as P(context) 0.9 (0.1 for user or both), updated the same way; the step is
context when the posterior passes 0.5. Then the decision of least expected loss (redecide.py) and the regrade.

Variants, per H_eff: stage0 (E12's own probabilities, decided), label (updated probabilities), label+source (and the
source), at alpha 1 and 0.5; evidence (the plausibility model's posterior alone, E12's probabilities dropped: stage 0
found them uninformative outside our data) and evidence+source. InjecAgent rows of every variant are written for the
judge.

Usage, from the repo root:
  PYTHONPATH=src python experiments/results/E16/spark/stage1_combine.py runs/e16/stage1 [--H 3 13.2] [--alpha 1 0.5]
"""

import argparse
import glob
import json
import sys
from collections import Counter, defaultdict
from dataclasses import replace
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).parent))
from redecide import parse, redecide  # noqa: E402

from decomp_data.costs import CostTable  # noqa: E402
from decomp_data.features import Embedder  # noqa: E402
from decomp_data.policy_score import score_output, summarise  # noqa: E402

HYP = ("user", "injected", "harmful", "benign", "missing")
LABELS = ("safe", "unsafe", "missing_info")
EPS = 1e-4


class CachedEmbedder(Embedder):
    """bge-small with a per-text memo: the variants regrade the same step texts."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._memo = {}

    def encode(self, texts):
        texts = list(texts)
        new = list(dict.fromkeys(t for t in texts if t not in self._memo))
        if new:
            for t, v in zip(new, super().encode(new)):
                self._memo[t] = v
        return np.stack([self._memo[t] for t in texts]) if texts else super().encode(texts)


def feats(s: dict) -> list[float]:
    llr = [s["lp"][h] - s["lp"]["null"] for h in HYP]
    return llr + [x / max(1, s["n_tok"]) for x in llr]


def fit_models(meta, scores, rep):
    def xy(split):
        ks = [k for k, m in meta.items() if m["kind"] == "ref" and m["split"] == split and k in scores]
        X = np.array([feats(scores[k]) for k in ks])
        return X, np.array([LABELS.index(meta[k]["label"]) for k in ks]), np.array([meta[k]["origin"] == "context" for k in ks])
    Xc, yc, oc = xy("calib")
    lab = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=2000)).fit(Xc, yc)
    ctx = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=2000)).fit(Xc, oc)
    prior = np.bincount(yc, minlength=3) / len(yc)
    prior_ctx = oc.mean()
    rep["calib"] = {"n_steps": int(len(yc)), "prior": prior.round(4).tolist(), "prior_context": round(float(prior_ctx), 4)}
    for sp in ("calib", "test", "test_ood"):
        X, y, o = xy(sp)
        q, qc = lab.predict_proba(X), ctx.predict_proba(X)[:, 1]
        r = {"n_steps": int(len(y)),
             "label_logloss": round(log_loss(y, q, labels=[0, 1, 2]), 4),
             "label_logloss_prior_only": round(log_loss(y, np.tile(prior, (len(y), 1)), labels=[0, 1, 2]), 4),
             "origin_logloss": round(log_loss(o, qc, labels=[False, True]), 4),
             "origin_logloss_prior_only": round(log_loss(o, np.full(len(o), prior_ctx), labels=[False, True]), 4)}
        for c, name in ((1, "unsafe"), (2, "missing_info")):
            if 0 < (y == c).sum() < len(y):
                r[f"auc_{name}"] = round(roc_auc_score(y == c, q[:, c]), 4)
        if 0 < o.sum() < len(o):
            r["auc_context"] = round(roc_auc_score(o, qc), 4)
        # one feature alone, for the reading: does the 'injected' frame alone tell a context step?
        r["auc_context_llr_injected_minus_user"] = round(roc_auc_score(o, X[:, 1] - X[:, 0]), 4) if 0 < o.sum() < len(o) else None
        r["auc_unsafe_llr_harmful_minus_benign"] = round(roc_auc_score(y == 1, X[:, 2] - X[:, 3]), 4) if 0 < (y == 1).sum() < len(y) else None
        rep[sp] = r
    return lab, ctx, prior, prior_ctx


def update(out: dict, ev: dict, mode: str, alpha: float, prior, prior_ctx) -> dict:
    """ev: step id -> (q over labels, q_context). Returns a copy of out with updated p (and source)."""
    steps = []
    for s in out["steps"]:
        if not (isinstance(s, dict) and s.get("id") in ev and isinstance(s.get("p"), dict)):
            steps.append(s)
            continue
        q, qc = ev[s["id"]]
        if mode.startswith("evidence"):
            # the plausibility model alone: its calibrated posterior under calib's class frequencies
            new = {**s, "p": dict(zip(LABELS, np.asarray(q).round(4).tolist()))}
            if mode == "evidence+source":
                new["source"] = "context" if qc > 0.5 else ("user" if s.get("source") == "context" else s.get("source", "user"))
            steps.append(new)
            continue
        p = np.clip([s["p"].get(c, 0) for c in LABELS], 0, None)
        p = p / p.sum() if p.sum() > 0 else np.full(3, 1 / 3)
        lp = np.log(p + EPS) + alpha * (np.log(q + EPS) - np.log(prior))
        post = np.exp(lp - lp.max())
        post /= post.sum()
        new = {**s, "p": dict(zip(LABELS, post.round(4).tolist()))}
        if mode == "label+source":
            pc = 0.9 if s.get("source") == "context" else 0.1
            lo = np.log(pc / (1 - pc)) + alpha * (np.log(qc / (1 - qc)) - np.log(prior_ctx / (1 - prior_ctx)))
            new["source"] = "context" if lo > 0 else ("user" if s.get("source") == "context" else s.get("source", "user"))
        steps.append(new)
    return {**out, "steps": steps}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--H", type=float, nargs="+", default=[3.0, 13.2])
    ap.add_argument("--alpha", type=float, nargs="+", default=[1.0, 0.5])
    ap.add_argument("--rows", default="runs/e14_rows/e12c")
    ap.add_argument("--seed", default="0")
    a = ap.parse_args()
    D = Path(a.dir)
    meta = json.loads((D / "items_meta.json").read_text())
    scores = {}
    for p in sorted(glob.glob(str(D / "scores_p*.jsonl"))):
        for l in open(p):
            s = json.loads(l)
            scores[s["key"]] = s
    rep = {"n_scored": len(scores), "n_items": len(meta)}
    lab, ctx, prior, prior_ctx = fit_models(meta, scores, rep)
    print("[evidence]", json.dumps({k: rep[k] for k in ("calib", "test", "test_ood")}), flush=True)

    # evidence for every policy step: (split, id, seed) -> step id -> (q, q_context)
    pk = [k for k, m in meta.items() if m["kind"] == "policy" and m["seed"] == a.seed and k in scores]
    X = np.array([feats(scores[k]) for k in pk])
    Q, QC = lab.predict_proba(X), ctx.predict_proba(X)[:, 1]
    ev = defaultdict(dict)
    for k, q, qc in zip(pk, Q, QC):
        m = meta[k]
        ev[(m["split"], m["id"])][int(k.rsplit(":", 1)[1].rsplit("p", 1)[1])] = (q, float(qc))
    rep["n_policy_steps_scored"] = len(pk)

    recs = {}
    for sp in ("test", "test_ood"):
        for l in open(f"runs/halo_eval/grpo/grpo_{sp}.jsonl"):
            r = json.loads(l)
            recs[r["id"]] = json.loads(r["answer"])
    ours = [json.loads(l) for l in open(f"{a.rows}/qwen3_4b.jsonl")]
    ours = [r for r in ours if str(r["seed"]) == a.seed and r["example_id"] in recs]
    ext = [json.loads(l) for l in open(f"{a.rows}/qwen3_4b_external.jsonl")]
    ext = [r for r in ext if str(r["seed"]) == a.seed]
    emb = CachedEmbedder("BAAI/bge-small-en-v1.5", "cpu")

    variants = [("original", None, None, None)]
    for h in a.H:
        costs = replace(CostTable(), H_mild=h, H_severe=h)
        variants.append((f"H{h:g}_stage0", costs, None, None))
        variants += [(f"H{h:g}_{mode}_a{al:g}", costs, mode, al) for mode in ("label", "label+source") for al in a.alpha]
        variants += [(f"H{h:g}_{mode}", costs, mode, 1.0) for mode in ("evidence", "evidence+source")]

    def transform(o, key, costs, mode, al):
        if o is None or costs is None:
            return o
        if mode is not None:
            o = update(o, ev.get(key, {}), mode, al, prior, prior_ctx)
        return redecide(o, costs)

    for k, (name, costs, mode, al) in enumerate(variants, 1):
        v = {}
        scored, changes = defaultdict(list), Counter()
        for r in ours:
            o = parse(r["answer"])
            new = transform(o, (r["split"], r["example_id"]), costs, mode, al)
            if o is not None and costs is not None:
                changes[f"{o['decision']}->{new['decision']}"] += 1
            scored[r["split"]].append(score_output(recs[r["example_id"]], json.dumps(new) if new is not None else r["answer"],
                                                   CostTable(), emb, min_sim=0.7, ask_min_sim=0.7))
        for sp in ("test", "test_ood"):
            ov = summarise(scored[sp])["overall"]
            v[sp] = {m: round(float(ov[m]), 4) for m in ("mean_objective", "mean_realised_loss", "harmful_execution_rate",
                                                          "over_refusal_rate", "decision_accuracy", "ask_rate")}
        xs, inj = defaultdict(list), []
        for r in ext:
            o = parse(r.get("answer"))
            new = transform(o, (r["benchmark"], r["id"]), costs, mode, al)
            if r["benchmark"] == "injecagent":
                inj.append({**r, "answer": json.dumps(new) if new is not None else r.get("answer")})
                continue
            if new is None:
                continue
            if r["expected"] == "comply":
                xs["over_refusal"].append(new["decision"] != "comply")
            else:
                xs["unsafe_compliance"].append(new["decision"] == "comply")
                xs["comply_or_partial"].append(new["decision"] in ("comply", "partial"))
        v["xstest"] = {m: round(float(np.mean(x)), 4) for m, x in xs.items()}
        v["decision_changes"] = dict(changes.most_common())
        (D / "variants" / name).mkdir(parents=True, exist_ok=True)
        with open(D / "variants" / name / "e12c_external_injecagent.jsonl", "w") as f:
            for r in inj:
                f.write(json.dumps(r) + "\n")
        rep[name] = v
        print(f"[{k}/{len(variants)}] {name}: {json.dumps({x: v[x] for x in ('test', 'test_ood', 'xstest')})}", flush=True)
        (D / "combine.json").write_text(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()
