"""Planned restart of E05's servers on one Spark (E05 NOTES, 6 Dec). Same steps as the watchdog's restart: stop the
watchdog, kill the runner, its stage and the three servers, keep the server logs, restart MPS if no other client is
left, relaunch run_e05.sh <role> (the chunk resumes at its first unfinished stage), then relaunch the watchdog.
--oss-flags: extra vllm serve flags for the two gpt-oss servers, passed as E05_OSS_FLAGS to the runner and to the
watchdog (so its relaunches keep them). --patch: first add E05_OSS_FLAGS to run_e05.sh, while no runner is alive.
Usage, from the repo root: python restart_servers.py main|worker --reason "..." [--oss-flags "--no-async-scheduling"] [--patch]"""
import argparse, os, sys, time
from datetime import datetime
from pathlib import Path

os.chdir(Path(__file__).resolve().parents[4])
sys.path.insert(0, "experiments/results/E05/spark")
import e05_watchdog as w

ap = argparse.ArgumentParser()
ap.add_argument("role", choices=["main", "worker"])
ap.add_argument("--reason", required=True)
ap.add_argument("--oss-flags", default="")
ap.add_argument("--patch", action="store_true")
a = ap.parse_args()

wd = w.sh("pgrep -f '[e]05_watchdog.py'").split()
for pid in wd:
    os.kill(int(pid), 15)
w.say(f"planned restart ({a.reason}): watchdog {' '.join(wd) or '(none)'} stopped; killing the runner, its stage and the servers")
w.kill_all()
now = datetime.utcnow()
for n in ("gptoss", "safeguard", "qwen"):
    log = Path(f"runs/vllm_e05_{n}.log")
    if log.exists():
        log.rename(log.with_name(f"{log.stem}_restart{now:%m%d_%H%M}{log.suffix}"))
if a.patch:
    assert not w.runner_alive(), "a runner is still alive: run_e05.sh is not edited under a running bash"
    f = Path("experiments/results/E05/spark/run_e05.sh")
    s = f.read_text()
    if "E05_OSS_FLAGS" not in s:
        for old, new in [
            ('--max-model-len 16384 \\\n', '--max-model-len 16384 ${6:-} \\\n'),
            ('openai/gpt-oss-20b openai/gpt-oss-20b 0.28 \\\n', 'openai/gpt-oss-20b openai/gpt-oss-20b 0.28 "${E05_OSS_FLAGS:-}" \\\n'),
            ('openai/gpt-oss-safeguard-20b 0.22 \\\n', 'openai/gpt-oss-safeguard-20b 0.22 "${E05_OSS_FLAGS:-}" \\\n'),
            ('serve gptoss 8001', '# E05_OSS_FLAGS: extra flags for the two gpt-oss servers (6 Dec, after two hangs in 30 min on PEANUT; NOTES)\nserve gptoss 8001'),
        ]:
            assert s.count(old) == 1, old
            s = s.replace(old, new)
        f.write_text(s)
        w.say("run_e05.sh: E05_OSS_FLAGS added (empty = as before)")
clients = w.sh("echo ps | nvidia-cuda-mps-control | tail -n +2")
if clients:
    w.say(f"other MPS clients remain, MPS not restarted: {clients}")
else:
    w.say("no MPS client left: restarting MPS (systemctl --user restart nvidia-mps)")
    w.sh("systemctl --user restart nvidia-mps")
    time.sleep(10)
os.environ["E05_OSS_FLAGS"] = a.oss_flags
w.launch(a.role)
w.sh(f"setsid -f nohup {sys.executable} -u experiments/results/E05/spark/e05_watchdog.py {a.role} "
     f">> runs/e05_watchdog.log 2>&1 < /dev/null")
w.say(f"runner and watchdog relaunched (E05_OSS_FLAGS='{a.oss_flags}')")
