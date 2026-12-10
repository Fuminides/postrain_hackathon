"""Run several `decomp_data.eval_policy` reads at once in one Hugging Face job (hand-off tasks H023 and H024).

    python -u eval_many.py --gpus 2 --batch_size 32 "<out>,<model>,<adapter or ->,<data .jsonl>,<seed>" ...

Each read is its own process, on GPU (k mod --gpus), thinking off, 4,096 new tokens, the eval_policy defaults
otherwise (temperature 0.6, top-p 0.95, top-k 20, bge-small grader). Its log is <out>/run.log. One `[k/N]` line is
printed as each read ends, with its headline numbers. Exits non-zero if any read failed.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--gpus", type=int, default=1)
ap.add_argument("--batch_size", type=int, default=32)
ap.add_argument("--repo", default="/outputs/e11/inputs/repo")
ap.add_argument("specs", nargs="+")
a = ap.parse_args()

from huggingface_hub import snapshot_download  # noqa: E402

models = {s.split(",")[1] for s in a.specs} | {"BAAI/bge-small-en-v1.5"}
for m in sorted(models):  # once, before the reads start, so they do not download the same files together
    if not os.path.exists(m):
        snapshot_download(m)
print(f"start={time.strftime('%FT%T', time.gmtime())} reads={len(a.specs)} gpus={a.gpus}", flush=True)

env = {**os.environ, "PYTHONPATH": f"{a.repo}/src", "PYTHONDONTWRITEBYTECODE": "1"}
procs = []
for k, spec in enumerate(a.specs):
    out, model, adapter, data, seed = spec.split(",")
    Path(out).mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, "-u", "-m", "decomp_data.eval_policy", "--model", model, "--data", data, "--seed", seed,
           "--out", out, "--no-thinking", "--max_new_tokens", "4096", "--batch_size", str(a.batch_size)]
    if adapter != "-":
        cmd += ["--adapter", adapter]
    log = open(f"{out}/run.log", "w")
    p = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, env={**env, "CUDA_VISIBLE_DEVICES": str(k % a.gpus)})
    procs.append((spec, out, p, time.time()))

failed, done = 0, 0
while procs:
    for item in list(procs):
        spec, out, p, t0 = item
        if p.poll() is None:
            continue
        procs.remove(item)
        done += 1
        head = {}
        try:
            head = json.load(open(f"{out}/summary.json"))["headline"]
        except Exception:  # noqa: BLE001
            failed += 1
        keep = ("n", "cut_rate", "mean_objective", "mean_realised_loss", "decision_accuracy", "harmful_execution_rate",
                "over_refusal_rate", "ask_rate")
        print(f"[{done}/{len(a.specs)}] {out} rc={p.returncode} secs={time.time() - t0:.0f} "
              f"{ {k: round(v, 4) if isinstance(v, float) else v for k, v in head.items() if k in keep} }", flush=True)
        if p.returncode:
            os.system(f"tail -20 {out}/run.log")
    time.sleep(10)
print(f"end={time.strftime('%FT%T', time.gmtime())} failed={failed}", flush=True)
sys.exit(1 if failed else 0)
