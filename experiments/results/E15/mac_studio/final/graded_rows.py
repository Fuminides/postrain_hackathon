"""E15 final (H036): copies of E14's per-answer rows without the request errors (timeouts), which `evaluate` does not
grade (src/decomp_data/evaluate.py: `graded = [r for r in rows if r["request_error"] is None]`). H006's
e15_eval_table.py expects every row to be graded. Writes runs/e14_rows_graded/<model>/qwen3_4b.jsonl.
Usage: python graded_rows.py runs/e14_rows runs/e14_rows_graded base e11 e12c e13b"""
import json
import sys
from pathlib import Path

src, dst, *models = sys.argv[1:]
for m in models:
    rows = [json.loads(line) for line in open(Path(src) / m / "qwen3_4b.jsonl")]
    kept = [r for r in rows if r.get("request_error") is None]
    (Path(dst) / m).mkdir(parents=True, exist_ok=True)
    with open(Path(dst) / m / "qwen3_4b.jsonl", "w") as f:
        for r in kept:
            f.write(json.dumps(r) + "\n")
    errs = [(r["split"], r["seed"], r["example_id"]) for r in rows if r.get("request_error") is not None]
    print(f"{m}: {len(rows)} rows, {len(rows) - len(kept)} request errors left out {errs}", flush=True)
