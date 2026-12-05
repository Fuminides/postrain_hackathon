"""Copied from experiments/results/E01/burrita/run_stages.py (burrita agent), unchanged.
Run the pilot stages one at a time so the run log holds one `[k/N]` line per stage (for the
machine dashboard). Each stage's own output goes to <log_dir>/<stage>.log.
Usage: python -u run_stages.py <config> <log_dir> [first_stage]"""
import subprocess, sys, time
from pathlib import Path

from decomp_data.cli import STAGES

config, log_dir = sys.argv[1], Path(sys.argv[2])
stages = STAGES[STAGES.index(sys.argv[3]):] if len(sys.argv) > 3 else STAGES
log_dir.mkdir(parents=True, exist_ok=True)
for k, s in enumerate(stages, 1):
    t0 = time.time()
    with open(log_dir / f"{s}.log", "w") as f:
        rc = subprocess.call([sys.executable, "-u", "-m", "decomp_data.cli", s, "--config", config],
                             stdout=f, stderr=subprocess.STDOUT)
    last = (log_dir / f"{s}.log").read_text().strip().splitlines()[-1:] or [""]
    print(f"[{k}/{len(stages)}] stage={s} secs={time.time() - t0:.0f} rc={rc} | {last[0][:150]}", flush=True)
    if rc != 0:
        sys.exit(rc)
