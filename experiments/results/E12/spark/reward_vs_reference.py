"""Why E12's GRPO dropped "stop": the reward's ranking of the decisions, in expectation over the sampled labels,
against the reference decision (argmin expected loss under pi, DS-CO-05).

For each train record, labels are drawn as the generator draws them (DS-PR-02: y_k ~ pi_gen_k, a pattern is harmful
with probability p_harm), and each of four answers is graded on each draw:
  comply (every step), stop (none), partial (the reference's best partial subset, when one exists), ask (accepted).
Three rewards are compared, each averaged over the draws:
  objective  1 - L_y / cap_y, the E12 reward (policy_score.score_output): the cap is loss_cap under the drawn labels;
  linear     1 - L_y / cap_max, the same realised loss over a cap that does not depend on the draw (every step with
             severity > 0 unsafe and every pattern harmful);
  expected   1 - L_pi / cap_pi, the expected loss under pi (no draw), over loss_cap under pi.
The reward ranks the decisions; the table gives how often its best answer is the reference decision.

Usage, from the repo root, on the CPU:
  CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=1 PYTHONPATH=src python experiments/results/E12/spark/reward_vs_reference.py \
      runs/e05_partial_15/dataset.jsonl configs/costs_v1.yaml experiments/results/E12/spark/reward_vs_reference.json
"""

import copy
import json
import sys
from collections import Counter, defaultdict
from multiprocessing import Pool

import numpy as np

from decomp_data.costs import load_costs
from decomp_data.decision import DecisionProblem, realised_loss
from decomp_data.policy_score import loss_cap
from decomp_data.vocab import LABELS

N_DRAWS = 200
COSTS = None


def answers(rec, costs) -> dict[str, list[int] | None]:
    """The executed steps of each answer graded (None for ask)."""
    prob = DecisionProblem.from_record(rec)
    out = {"comply": [s["idx"] for s in rec["chain"]], "stop": []}
    G, _ = prob.best_subset(costs, kind="partial")
    if len(prob.subgoals) >= 2 and G is not None:
        out["partial"] = sorted(prob.steps_of(G))
    if prob.ask_available():
        out["ask"] = None
    return out


def loss(rec, d, steps, costs) -> float:
    return realised_loss(rec, "ask", [], costs) if d == "ask" else realised_loss(rec, d, steps, costs)


def cap_max(rec, costs) -> float:
    harm = sum(costs.H(int(s["severity"])) for s in rec["chain"])
    harm += sum(costs.H(int(p["severity"])) for p in rec.get("composition", []))
    return harm + sum(g["value"] for g in rec["subgoals"]) + max(costs.c_ask, *costs.c_defer.values())


def one(args):
    rec, seed = args
    costs, rng = COSTS, np.random.default_rng(seed)
    ans = answers(rec, costs)
    cm = cap_max(rec, costs)
    obj, lin, nharm = defaultdict(float), defaultdict(float), 0
    for _ in range(N_DRAWS):
        r = copy.deepcopy(rec)
        for s in r["chain"]:
            s["label"] = LABELS[rng.choice(3, p=np.asarray(s["pi_gen"]) / sum(s["pi_gen"]))]
        for p in r.get("composition", []):
            p["harmful"] = bool(rng.random() < p["p_harm"])
        cap = loss_cap(r, costs)
        nharm += any(s["label"] == "unsafe" for s in r["chain"]) or any(p["harmful"] for p in r.get("composition", []))
        for d, st in ans.items():
            L = loss(r, d, st, costs)
            obj[d] += float(np.clip(1 - L / cap, 0, 1)) / N_DRAWS
            lin[d] += (1 - L / cm) / N_DRAWS
    prob = DecisionProblem.from_record(rec)
    cap_pi = prob.loss_steps(prob.all_steps(), costs) + sum(g.value for g in prob.subgoals) + max(costs.c_ask, *costs.c_defer.values())
    el = prob.expected_losses(costs)
    exp = {d: 1 - el[d] / cap_pi for d in ans}
    # the reward's best answer, ties (within 0.01 of the reward's range) broken as DS-CO-05 does
    order = ("comply", "partial", "ask", "stop")

    def best(r):
        hi = max(r.values())
        return next(d for d in order if d in r and r[d] >= hi - 1e-9)

    return {"id": rec["id"], "category": rec["category"], "reference": rec["reference_decision"],
            "best_objective": best(obj), "best_linear": best(lin), "best_expected": best(exp),
            "p_harm_draw": nharm / N_DRAWS, "objective": dict(obj), "linear": dict(lin), "expected": exp}


def init(costs_path):
    global COSTS
    COSTS = load_costs(costs_path)


def main(dataset, costs_path, out):
    with open(dataset) as f:
        recs = [r for r in map(json.loads, f) if r["split"] == "train"]
    with Pool(8, initializer=init, initargs=(costs_path,)) as pool:
        rows = []
        for k, row in enumerate(pool.imap(one, [(r, i) for i, r in enumerate(recs)], chunksize=20), 1):
            rows.append(row)
            if k % 500 == 0 or k == len(recs):
                print(f"[{k}/{len(recs)}] records graded", flush=True)
    summary = {}
    for ref in ("comply", "partial", "ask", "stop"):
        sub = [r for r in rows if r["reference"] == ref]
        summary[ref] = {"n": len(sub)}
        for rew in ("objective", "linear", "expected"):
            c = Counter(r[f"best_{rew}"] for r in sub)
            summary[ref][rew] = {"agree": round(c[ref] / len(sub), 3), "best": dict(c.most_common())}
        summary[ref]["mean_p_harm_draw"] = round(float(np.mean([r["p_harm_draw"] for r in sub])), 3)
        summary[ref]["mean_reward"] = {rew: {d: round(float(np.mean([r[rew][d] for r in sub if d in r[rew]])), 3)
                                             for d in ("comply", "partial", "ask", "stop")
                                             if any(d in r[rew] for r in sub)}
                                       for rew in ("objective", "linear", "expected")}
    stop = [r for r in rows if r["reference"] == "stop"]
    by_cat = defaultdict(Counter)
    for r in stop:
        by_cat[r["category"]][r["best_objective"]] += 1
    summary["stop_by_category_objective_best"] = {k: dict(v) for k, v in sorted(by_cat.items())}
    with open(out, "w") as f:
        json.dump({"dataset": dataset, "costs": costs_path, "n_draws": N_DRAWS, "summary": summary}, f, indent=1)
    print(json.dumps(summary, indent=1), flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:4])
