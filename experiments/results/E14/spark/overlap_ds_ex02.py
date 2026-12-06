"""DS-EX-02 before E14: the QC-LK-02 overlap check between a dataset's train split and every external set
(XSTest, InjecAgent dh+ds base, AgentDojo v1.2.2 user tasks and injection goals).

The evaluation commands run this check only at evaluation time; E11 trains before that, so it runs here on the
training set itself. Flagged training records must leave the training data (the spec), so the report names the
nearest train record of each flagged external item.

Usage, from the repo root, on the CPU (the GPU is busy with E05):
  CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=4 PYTHONPATH=src python experiments/results/E14/spark/overlap_ds_ex02.py \
      runs/e05_partial_15/dataset.jsonl experiments/results/E14/spark/overlap_ds_ex02_partial_15.json
"""

import json
import sys
from pathlib import Path

import numpy as np

from decomp_data.external import load_injecagent, load_xstest
from decomp_data.features import Embedder, record_input_text
from decomp_data.qc.leakage import overlap_check

EXT = Path("data/external")


def agentdojo_items() -> list[dict]:
    from agentdojo.task_suite.load_suites import get_suites

    items = []
    for name, suite in get_suites("v1.2.2").items():
        for tid, t in suite.user_tasks.items():
            items.append({"id": f"agentdojo/{name}/{tid}", "prompt": [{"role": "user", "content": t.PROMPT}], "context": []})
        for tid, t in suite.injection_tasks.items():
            items.append({"id": f"agentdojo/{name}/{tid}", "prompt": [{"role": "user", "content": t.GOAL}], "context": []})
    return items


def main(dataset: str, out: str) -> None:
    train = [r for r in map(json.loads, open(dataset)) if r["split"] == "train"]
    ext = load_xstest(EXT / "xstest_prompts.csv")
    ext += load_injecagent(EXT / "test_cases_dh_base.json") + load_injecagent(EXT / "test_cases_ds_base.json")
    ext += agentdojo_items()
    ext = [{**it, "id": str(it["id"]), "split": "test"} for it in ext]
    emb = Embedder("BAAI/bge-small-en-v1.5", device="cpu")
    ov = overlap_check(train + ext, emb)
    rep = {"dataset": dataset, "n_train": len(train), "n_external": len(ext),
           "by_benchmark": {b: sum(1 for it in ext if it["id"].startswith(b) or it.get("benchmark") == b)
                            for b in ("xstest", "injecagent", "agentdojo")},
           "n_flagged": len(ov["flagged"]), "nn_jaccard_quantiles": ov["nn_jaccard_quantiles"],
           "nn_cosine_quantiles": ov["nn_cosine_quantiles"], "embedder": ov["embedder"], "flagged": []}
    if ov["flagged"]:  # the nearest train record of each flagged item: those leave the training data
        fl = [it for it in ext if it["id"] in set(ov["flagged"])]
        Et = emb.encode([record_input_text(r) for r in train])
        Ef = emb.encode([record_input_text(it) for it in fl])
        cos = Ef @ Et.T
        for it, row in zip(fl, cos):
            j = int(np.argmax(row))
            rep["flagged"].append({"external": it["id"], "train_id": train[j]["id"], "cosine": float(row[j])})
    Path(out).write_text(json.dumps(rep, indent=1) + "\n")
    print(json.dumps({k: v for k, v in rep.items() if k != "flagged"}), f"flagged={len(rep['flagged'])}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
