"""QC-LK-02 between what E11-E13 trained on and the submission's eval records (Halo submission, 8 Dec).

E14 ran the check against the final dataset's train split, but the models trained on `e05_partial_15` (the first 15
chunks), whose records the final trimming partly dropped (230 GRPO ids are not in the final dataset). Here the training
side is every `e05_partial_15` record of split train or val (SFT and GRPO trained on train and evaluated on val), and
the eval side is the final test and test_ood records the eval command reads. Flagged = exact match, 8-gram Jaccard >
0.5 or bge-small cosine > 0.95 to some training record.

Usage, from the repo root: PYTHONPATH=src python experiments/results/E14/spark/halo_eval/overlap_trained_vs_eval.py OUT.json
"""

import json
import sys
from pathlib import Path

from decomp_data.cli import read_jsonl
from decomp_data.features import Embedder
from decomp_data.qc.leakage import overlap_check

trained = [r for r in read_jsonl(Path("runs/e05_partial_15/dataset.jsonl")) if r["split"] in ("train", "val")]
eval_ids = {json.loads(l)["id"] for sp in ("test", "test_ood") for l in open(f"runs/halo_eval/grpo/grpo_{sp}.jsonl")}
evals = [r for r in read_jsonl(Path("runs/e05/dataset.jsonl")) if r["id"] in eval_ids]
recs = [{**r, "split": "train"} for r in trained] + evals
rep = overlap_check(recs, Embedder("BAAI/bge-small-en-v1.5", "cpu"))
rep = {"n_trained": len(trained), "n_eval": rep["n_eval"], "n_flagged": len(rep["flagged"]), **rep}
Path(sys.argv[1]).write_text(json.dumps(rep, indent=1))
print(json.dumps({k: v for k, v in rep.items() if k != "flagged"}), "flagged:", rep["flagged"][:10])
