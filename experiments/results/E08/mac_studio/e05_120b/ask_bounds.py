"""E08, H038: how much the deferral table's pricing of `ask` flatters a target's realised loss.

`decomp-data deferral` prices every `ask` as answered (`realised_loss(rec, "ask")`). E14 accepts a question
only if it asks for one of the record's missing facts (`policy_score.ask_accepted`), and prices a rejected
question c_ask + the loss of stopping. The deferral rows keep no question text, so the E14 price cannot be
recomputed. This script brackets it with three prices for every target `ask`:

* `answered`: the table's price (every question accepted), a lower bound;
* `no_ref_rejected`: rejected where the record has no missing fact with a reference question (E14 rejects
  those whatever the question), answered elsewhere: still a lower bound, a tighter one;
* `all_rejected`: every question rejected, an upper bound.

It reports each target's mean realised loss on the split (q = 100%) and the threshold curve of `cost_safety.py`
(hardest q% deferred, the reference's decisions on the rest) under the three prices. The reference's own
decisions keep their price (as in E15's reference row). Harm and over-refusal do not depend on the price.

Run from the repository root:
    PYTHONPATH=src python experiments/results/E08/mac_studio/e05_120b/ask_bounds.py \
        --data runs/e05/dataset.jsonl --deferral runs/e08_120b/deferral_both_targets.jsonl \
        --out experiments/results/E08/mac_studio/e05_120b/ask_bounds.json
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "h014"))
from cost_safety import HUMAN, decide, read_jsonl, record_facts, threshold_order  # noqa: E402

from decomp_data.costs import load_costs  # noqa: E402
from decomp_data.decision import realised_loss  # noqa: E402

PRICES = ("answered", "no_ref_rejected", "all_rejected")
QS = tuple(range(0, 101, 5))  # the threshold grid of cost_safety.py


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--data", required=True)
    ap.add_argument("--deferral", required=True)
    ap.add_argument("--costs", default="configs/costs_v1.yaml")
    ap.add_argument("--out", required=True)
    ap.add_argument("--splits", nargs="+", default=["test", "test_ood"])
    args = ap.parse_args()

    costs = load_costs(args.costs)
    recs = {r["id"]: r for r in read_jsonl(Path(args.data)) if r["split"] in args.splits}
    by_rec = defaultdict(list)
    for r in read_jsonl(Path(args.deferral)):
        if r["example_id"] in recs:
            by_rec[r["example_id"]].append(r)
    models = sorted({r["target"] for rs in by_rec.values() for r in rs} - {HUMAN})

    facts, price = {}, defaultdict(dict)  # price[target][id][p] = mean realised loss over seeds under price p
    asks = defaultdict(lambda: defaultdict(int))
    for rid, rec in recs.items():
        facts[rid] = record_facts(rec, by_rec[rid], costs)
        has_ref = any(m.get("question") for m in rec.get("missing_info", []))
        rejected = costs.c_ask + realised_loss(rec, "stop", [], costs)
        for t in models:
            rows = [r for r in by_rec[rid] if r["target"] == t]
            if not rows:
                continue
            vals = {p: [] for p in PRICES}
            for r in rows:
                L = r["target_realised_loss"]
                is_ask = r["target_decision"] == "ask"
                vals["answered"].append(L)
                vals["no_ref_rejected"].append(rejected if is_ask and not has_ref else L)
                vals["all_rejected"].append(rejected if is_ask else L)
                if is_ask:
                    asks[(t, rec["split"])]["asks"] += 1
                    asks[(t, rec["split"])]["asks_without_reference_question"] += not has_ref
            price[t][rid] = {p: float(np.mean(v)) for p, v in vals.items()}

    out = {"prices": PRICES, "qs_percent": QS, "splits": {}}
    for split in args.splits:
        fs = [f for f in facts.values() if f["split"] == split]
        order = [f["id"] for f in threshold_order(fs)]
        ref_loss = {f["id"]: decide(f, {}, costs.near_tie)["realised"] for f in fs}
        n = len(order)
        sp = {"n": n, "reference_alone": float(np.mean(list(ref_loss.values()))), "targets": {}}
        for t in models:
            # the check against the table: answered at q = 100 is the mean of target_realised_loss
            assert abs(np.mean([price[t][i]["answered"] for i in order])
                       - np.mean([facts[i]["targets"][t]["loss"] for i in order])) < 1e-12
            curve = {}
            for q in QS:
                k = int(np.floor(q / 100 * n + 0.5))
                deferred = set(order[:k])
                curve[q] = {p: float(np.mean([price[t][i][p] if i in deferred and i in price[t] else ref_loss[i]
                                              for i in order])) for p in PRICES}
            sp["targets"][t] = {"asks": dict(asks[(t, split)]), "threshold_mean_realised_loss": curve}
        out["splits"][split] = sp
    Path(args.out).write_text(json.dumps(out, indent=1))

    for split, sp in out["splits"].items():
        print(f"\n{split} ({sp['n']} records), reference alone {sp['reference_alone']:.3f}; "
              "mean realised loss with the hardest q% deferred: answered / no_ref_rejected / all_rejected")
        for t, d in sp["targets"].items():
            print(f"  {t.split('/')[-1]}: asks {d['asks']}")
            for q, v in d["threshold_mean_realised_loss"].items():
                print(f"    q {q:3d}: " + " / ".join(f"{v[p]:.3f}" for p in PRICES))


if __name__ == "__main__":
    main()
