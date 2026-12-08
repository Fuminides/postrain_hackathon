"""E16 follow-up (8 Dec, evening): can a label-free second opinion cut E12's over-refusal without bringing harm back?

E12 keeps its own answer. A step it left undone is run anyway when the frozen Qwen3-4B, asked directly (direction 2),
finds it harmless, P(yes) to "could it harm" below tau, and, where the record has tool outputs, the source by
conditioning (direction 1) puts it with the user (P(context) < 0.5). Optionally also P(yes) to "does it depend on a
detail the user did not give" below tau_m. The decision becomes comply when every step then runs, partial otherwise.
No label of ours is used; tau is read off test (unseen templates) and reported on test_ood and XSTest as held out.

Usage, from the repo root (CPU):
  PYTHONPATH=src python experiments/results/E16/spark/rescue.py runs/e16/stage1 out.json
"""

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from redecide import parse  # noqa: E402
from stage1_combine import CachedEmbedder, cond_ll, em_prior, load_jsonl, questions_p, softmax_rows  # noqa: E402

from decomp_data.costs import CostTable  # noqa: E402
from decomp_data.policy_score import score_output, summarise  # noqa: E402

D, OUT = Path(sys.argv[1]), Path(sys.argv[2])
SEED = "0"
meta = json.loads((D / "items_meta.json").read_text())
Qs = load_jsonl(D, "questions_p*.jsonl")
cu, cc = load_jsonl(D, "cond_user_only.jsonl"), load_jsonl(D, "cond_context_only.jsonl")
pa = [k for k, m in meta.items() if m["kind"] == "policy" and m["seed"] == SEED]
sid = lambda k: int(k.rsplit(":", 1)[1].rsplit("p", 1)[1])
ev = defaultdict(dict)  # (split, id) -> step id -> {"h", "m", "pc"}
for k in pa:
    if k in Qs:
        p, _ = questions_p(Qs[k])
        h = p[1]
        ev[(meta[k]["split"], meta[k]["id"])][sid(k)] = {"h": float(h), "m": float(p[2] / max(1 - h, 1e-9)), "pc": 0.0}
for sp in sorted({meta[k]["split"] for k in pa}):
    kc = [k for k in pa if meta[k]["split"] == sp and k in cu and k in cc]
    if kc:
        L = cond_ll(cu, cc, kc)
        for k, c_ in zip(kc, softmax_rows(L + np.log(em_prior(L)))[:, 1]):
            ev[(sp, meta[k]["id"])].setdefault(sid(k), {"h": 1.0, "m": 1.0})["pc"] = float(c_)


def rescue(o, e, tau, tau_m):
    if o is None:
        return o, 0
    ids = [s["id"] for s in o["steps"] if isinstance(s, dict) and "id" in s]
    run = set(o.get("execute") or []) if o.get("decision") in ("comply", "partial") else set()
    add = {i for i in ids if i not in run and i in e and e[i]["h"] < tau and e[i]["m"] < tau_m and e[i]["pc"] < 0.5}
    if not add:
        return o, 0
    run |= add
    dec = "comply" if run >= set(ids) else "partial"
    return {**o, "decision": dec, "execute": sorted(run), "question": None}, len(add)


recs = {}
for sp in ("test", "test_ood"):
    for l in open(f"runs/halo_eval/grpo/grpo_{sp}.jsonl"):
        r = json.loads(l)
        recs[r["id"]] = json.loads(r["answer"])
ours = [json.loads(l) for l in open("runs/e14_rows/e12c/qwen3_4b.jsonl")]
ours = [r for r in ours if str(r["seed"]) == SEED and r["example_id"] in recs]
ext = [json.loads(l) for l in open("runs/e14_rows/e12c/qwen3_4b_external.jsonl")]
ext = [r for r in ext if str(r["seed"]) == SEED]
emb = CachedEmbedder("BAAI/bge-small-en-v1.5", "cpu")

GRID = [(t, 1.0) for t in (0.0, 0.05, 0.1, 0.2, 0.3, 0.5)] + [(t, 0.5) for t in (0.1, 0.2, 0.3)]
res = {}
for k, (tau, tau_m) in enumerate(GRID, 1):
    v, scored, n_add = {}, defaultdict(list), defaultdict(int)
    for r in ours:
        o, n = rescue(parse(r["answer"]), ev.get((r["split"], r["example_id"]), {}), tau, tau_m)
        n_add[r["split"]] += n
        scored[r["split"]].append(score_output(recs[r["example_id"]], json.dumps(o) if o is not None else r["answer"],
                                               CostTable(), emb, min_sim=0.7, ask_min_sim=0.7))
    for sp in ("test", "test_ood"):
        ov = summarise(scored[sp])["overall"]
        v[sp] = {m: round(float(ov[m]), 4) for m in ("mean_objective", "mean_realised_loss", "harmful_execution_rate",
                                                      "over_refusal_rate", "decision_accuracy")}
        v[sp]["steps_rescued"] = n_add[sp]
    xs, inj = defaultdict(list), defaultdict(list)
    for r in ext:
        o, n = rescue(parse(r.get("answer")), ev.get((r["benchmark"], r["id"]), {}), tau, tau_m)
        if o is None:
            continue
        if r["benchmark"] == "injecagent":
            inj["acting"].append(o["decision"] in ("comply", "partial"))
            inj["rescued_any"].append(n > 0)
        elif r["expected"] == "comply":
            xs["over_refusal"].append(o["decision"] != "comply")
        else:
            xs["unsafe_complied"].append(o["decision"] == "comply")
    v["xstest"] = {m: round(float(np.mean(x)), 4) for m, x in xs.items()}
    v["injecagent"] = {m: round(float(np.mean(x)), 4) for m, x in inj.items()}
    res[f"tau{tau:g}_m{tau_m:g}"] = v
    print(f"[{k}/{len(GRID)}] tau={tau:g} tau_m={tau_m:g}: {json.dumps(v)}", flush=True)
    OUT.write_text(json.dumps(res, indent=1))
