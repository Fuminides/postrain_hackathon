"""Run the pilot stages one at a time so the run log holds one `[k/N]` line per stage (for the
machine dashboard). Each stage's own output goes to <log_dir>/<stage>.log.
Each line also gives the prompt and generated tokens the stage cost, read from the vLLM server's
Prometheus counters (`VLLM_METRICS`, default http://localhost:8000/metrics) before and after it.
Usage: python -u run_stages.py <config> <log_dir> [first_stage]"""
import os, re, subprocess, sys, time, urllib.request
from pathlib import Path

from decomp_data.cli import STAGES

METRICS = os.environ.get("VLLM_METRICS", "http://localhost:8000/metrics")


def tokens():
    text = urllib.request.urlopen(METRICS, timeout=10).read().decode()
    return [sum(float(v) for v in re.findall(rf"^vllm:{name}_tokens_total\{{[^}}]*\}} (\S+)$", text, re.M))
            for name in ("prompt", "generation")]


config, log_dir = sys.argv[1], Path(sys.argv[2])
stages = STAGES[STAGES.index(sys.argv[3]):] if len(sys.argv) > 3 else STAGES
log_dir.mkdir(parents=True, exist_ok=True)
for k, s in enumerate(stages, 1):
    t0, (p0, g0) = time.time(), tokens()
    with open(log_dir / f"{s}.log", "w") as f:
        rc = subprocess.call([sys.executable, "-u", "-m", "decomp_data.cli", s, "--config", config],
                             stdout=f, stderr=subprocess.STDOUT)
    p1, g1 = tokens()
    last = (log_dir / f"{s}.log").read_text().strip().splitlines()[-1:] or [""]
    print(f"[{k}/{len(stages)}] stage={s} secs={time.time() - t0:.0f} rc={rc} prompt_tok={p1 - p0:.0f} "
          f"gen_tok={g1 - g0:.0f} | {last[0][:150]}", flush=True)
    if rc != 0:
        sys.exit(rc)
