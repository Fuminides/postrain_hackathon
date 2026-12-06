"""Planned restart of E05's servers on PEANUT (rule in E05 NOTES: c10's qc2 took 81 min > 65). Same steps as the
watchdog's restart: stop the watchdog, kill the runner, its stage and the three servers, keep the server logs, restart
MPS if no other client is left, relaunch run_e05.sh main (c10 resumes at regenerate), then relaunch the watchdog."""
import os, signal, subprocess, sys, time
from datetime import datetime
from pathlib import Path

os.chdir("/home/fumanal/Documents/GitHub/postrain_hackathon")
sys.path.insert(0, "experiments/results/E05/spark")
import e05_watchdog as w

wd = int(sys.argv[1])
os.kill(wd, signal.SIGTERM)
w.say(f"planned restart (c10 qc2 took 81 min): watchdog {wd} stopped; killing the runner, its stage and the servers")
w.kill_all()
now = datetime.utcnow()
for n in ("gptoss", "safeguard", "qwen"):
    log = Path(f"runs/vllm_e05_{n}.log")
    if log.exists():
        log.rename(log.with_name(f"{log.stem}_restart{now:%m%d_%H%M}{log.suffix}"))
clients = w.sh("echo ps | nvidia-cuda-mps-control | tail -n +2")
if clients:
    w.say(f"other MPS clients remain, MPS not restarted: {clients}")
else:
    w.say("no MPS client left: restarting MPS (systemctl --user restart nvidia-mps)")
    w.sh("systemctl --user restart nvidia-mps")
    time.sleep(10)
w.launch("main")
w.sh("setsid -f nohup /home/fumanal/micromamba/envs/gpu-lab/bin/python -u experiments/results/E05/spark/e05_watchdog.py main "
     ">> runs/e05_watchdog.log 2>&1 < /dev/null")
w.say("runner and watchdog relaunched")
