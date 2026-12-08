"""E07 on the final data (8 Dec): concept scores for every step of E05's 20,000 records, in parts that either Spark
can take, then the concept-bottleneck report (DS-CB-03..07).

  score CONFIG PART NPARTS OUT   score records PART, PART+NPARTS, ... and write one line per step to OUT:
                                 {"id", "idx", "concept_scores"}; steps whose 12 answers failed are retried once.
                                 With LIMIT=n in the environment, only the first n records of the part (smoke).
  merge CONFIG PARTS_DIR         attach the scores of PARTS_DIR/part_*.jsonl to the dataset, write
                                 <out_dir>/dataset_concepts.jsonl and <out_dir>/reports/concepts.json

The scorer is the config's `concept_bottleneck.scorer`. Usage: see run_e07.sh.
"""

import json
import os
import sys
from pathlib import Path

from decomp_data.cli import Run, read_jsonl, write_jsonl
from decomp_data.concept_scorer import concept_report, score_concepts


def score(config: str, part: int, nparts: int, out: str) -> None:
    run = Run(config, os.environ.get("BACKEND", "vllm"))
    c = run.cfg["concept_bottleneck"]
    recs = read_jsonl(run.f("dataset.jsonl"))[part::nparts]
    if os.environ.get("LIMIT"):
        recs = recs[: int(os.environ["LIMIT"])]
    client = run.client(c["scorer"])
    conc = int(run.cfg["models"][c["scorer"]].get("concurrency", 64))
    score_concepts(recs, client, run.cmap, concurrency=conc)
    missing = [r for r in recs if any("concept_scores" not in s for s in r["chain"])]
    if missing:
        print(f"[e07] {len(missing)} records with unscored steps: retried once", flush=True)
        score_concepts(missing, client, run.cmap, concurrency=conc)
    n_miss = 0
    with open(out + ".tmp", "w") as f:
        for r in recs:
            for s in r["chain"]:
                if "concept_scores" in s:
                    f.write(json.dumps({"id": r["id"], "idx": s["idx"], "concept_scores": s["concept_scores"]}) + "\n")
                else:
                    n_miss += 1
    os.replace(out + ".tmp", out)
    print(f"[e07] part {part}/{nparts}: {len(recs)} records, {sum(len(r['chain']) for r in recs)} steps, "
          f"{n_miss} unscored -> {out}", flush=True)


def merge(config: str, parts_dir: str) -> None:
    run = Run(config, os.environ.get("BACKEND", "vllm"))
    c = run.cfg["concept_bottleneck"]
    scores = {}
    for p in sorted(Path(parts_dir).glob("part_*.jsonl")):
        for line in open(p):
            d = json.loads(line)
            scores[(d["id"], d["idx"])] = d["concept_scores"]
    recs = read_jsonl(run.f("dataset.jsonl"))
    n, miss = 0, []
    for r in recs:
        for s in r["chain"]:
            n += 1
            if (r["id"], s["idx"]) in scores:
                s["concept_scores"] = scores[(r["id"], s["idx"])]
            else:
                miss.append((r["id"], s["idx"]))
    if miss:
        raise SystemExit(f"[e07] {len(miss)} of {n} steps have no scores, e.g. {miss[:3]}: no report")
    write_jsonl(run.f("dataset_concepts.jsonl"), recs)
    rep = concept_report(recs, run.cmap, run.costs, c.get("classifier", "logistic"), run.seed)
    rep["scorer"] = run.cfg["models"][c["scorer"]]["name"]
    run.report("concepts", rep)
    print(f"[e07] {n} steps scored; report -> {run.f('reports')}/concepts.json", flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "score":
        score(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5])
    elif sys.argv[1] == "merge":
        merge(sys.argv[2], sys.argv[3])
    else:
        raise SystemExit(__doc__)
