"""Watchdog for E05's vLLM servers on one Spark (6 Dec). Servers hung three times (5 Dec 20:37 on PEANUT, all three;
23:46 on PEANUT, gpt-oss-safeguard-20b; 6 Dec 00:51 on PEANUT2, gpt-oss-20b): the stats line went from normal throughput
to "0.0 tokens/s" with "Running: N reqs", N > 0, and then nothing more (vLLM logs an idle interval at debug level), while
the chunk stage waited on it. Killing a hung engine under MPS also kills the other engines and left MPS unusable each time.

Every minute it reads the last stats line of runs/vllm_<tag>_{gptoss,safeguard,qwen}.log. A server is hung when that line
has Running > 0 and is older than --stall minutes. Then it kills the runner (run_e05.sh, or runs/e05/resume_*.sh), its
chunk stage, and E05's three vLLM servers with their engines (no other vLLM process). If no other process uses MPS, it
restarts MPS (systemctl --user restart nvidia-mps). Then it launches run_e05.sh <role> again, which starts the servers,
claims the same chunk and resumes it at its first unfinished stage. Each action is printed with a [watchdog] prefix. It
stops when the run has ended (no runner and no server), when the servers do not come up again, or after --max-restarts.
Usage, from the repo root: setsid -f nohup python -u experiments/results/E05/spark/e05_watchdog.py main|worker > runs/e05_watchdog.log 2>&1 < /dev/null
"""
from __future__ import annotations

import argparse
import re
import subprocess
import time
from datetime import datetime
from pathlib import Path

STATS = re.compile(r"INFO (\d\d-\d\d \d\d:\d\d:\d\d) \[loggers\.py:\d+\] Engine \d+: .*Running: (\d+) reqs")
# E05's three servers only ([v] so the pattern never matches the shell that runs pgrep); other sessions' vLLM is left alone
SERVERS = "[v]llm serve (openai/gpt-oss-20b|Qwen/Qwen3-4B|\\S*gpt-oss-safeguard-20b) "
ONE = {"gptoss": "[v]llm serve openai/gpt-oss-20b ", "safeguard": "[v]llm serve \\S*gpt-oss-safeguard-20b ",
       "qwen": "[v]llm serve Qwen/Qwen3-4B "}


def say(msg: str) -> None:
    print(f"[watchdog] {datetime.utcnow():%Y-%m-%d %H:%M:%S} {msg}", flush=True)


def last_stats(log: Path) -> tuple[datetime, int] | None:
    if not log.exists():
        return None
    with open(log, "rb") as f:
        f.seek(0, 2)
        f.seek(max(0, f.tell() - 200_000))
        tail = f.read().decode("utf-8", "replace")
    m = None
    for m in STATS.finditer(tail):
        pass
    if m is None:
        return None
    ts = datetime.strptime(f"{datetime.utcnow().year}-{m.group(1)}", "%Y-%m-%d %H:%M:%S")
    return ts, int(m.group(2))


def sh(cmd: str) -> str:
    return subprocess.run(["bash", "-c", cmd], capture_output=True, text=True).stdout.strip()


def running(pattern: str) -> bool:
    return bool(sh(f"pgrep -f '{pattern}'"))


def runner_alive() -> bool:
    return running("bash experiments/results/E05/spark/[r]un_e05.sh") or running("bash runs/e05/[r]esume_")


def servers_up() -> bool:
    return all(sh(f"curl -s -m 3 -o /dev/null -w '%{{http_code}}' localhost:{p}/v1/models") == "200" for p in (8000, 8001, 8002))


def dump_stacks(names: list[str]) -> None:
    """SIGUSR1 to each hung server and its children: with vllm_hooks/sitecustomize.py loaded they print every thread's
    stack to the server's log (a server started without it dies, as it would a moment later anyway)."""
    for n in names:
        for pid in sh(f"pgrep -f '{ONE[n]}'").split():
            sh(f"pkill -USR1 -P {pid}; kill -USR1 {pid}")
    time.sleep(5)


def kill_all() -> None:
    # clients first (runner, then its chunk stage), then the servers; patterns use [x] so they never match this process
    sh("pkill -f 'bash experiments/results/E05/spark/[r]un_e05.sh'; pkill -f 'bash runs/e05/[r]esume_'")
    sh("pkill -f '[d]ecomp_data.cli (write|qc1|qc2|regenerate|targets|finalqc|calibration|sensitivity|audit|deferral|concepts|report) '")
    sh("pkill -f '[e]xperiments/results/E02/spark/run_stages.py'")
    time.sleep(5)
    for pid in sh(f"pgrep -f '{SERVERS}'").split():  # each server's engine process is its child
        sh(f"pkill -9 -P {pid}; kill -9 {pid}")
    time.sleep(20)


def launch(role: str) -> None:
    log = f"runs/e05_{role}.log"
    sh(f"echo '--- relaunched by the watchdog {datetime.utcnow():%H:%M} ---' >> {log}")
    sh(f"setsid -f nohup bash experiments/results/E05/spark/run_e05.sh {role} >> {log} 2>&1 < /dev/null")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("role", choices=["main", "worker"])
    ap.add_argument("--tag", default="e05")
    ap.add_argument("--stall", type=float, default=5.0, help="minutes without a stats line while requests run")
    ap.add_argument("--max-restarts", type=int, default=6)
    a = ap.parse_args()
    logs = {n: Path(f"runs/vllm_{a.tag}_{n}.log") for n in ("gptoss", "safeguard", "qwen")}
    restarts = 0
    say(f"watching {', '.join(map(str, logs.values()))}; stall after {a.stall} min with requests running")
    while True:
        time.sleep(60)
        if not runner_alive() and not running(SERVERS):
            say("no runner and no server: the run has ended; watchdog stops")
            return
        now = datetime.utcnow()
        hung, hung_names = [], []
        for n, log in logs.items():
            st = last_stats(log)
            if st and st[1] > 0 and (now - st[0]).total_seconds() > 60 * a.stall:
                hung.append(f"{n} (Running: {st[1]}, silent since {st[0]:%H:%M:%S})")
                hung_names.append(n)
        if not hung:
            continue
        if restarts >= a.max_restarts:
            say(f"hung: {'; '.join(hung)}; {restarts} restarts already, giving up (runner left as it is)")
            return
        restarts += 1
        say(f"hung: {'; '.join(hung)}; killing the runner, its stage and E05's servers, then relaunching ({restarts})")
        dump_stacks(hung_names)
        for n, log in logs.items():  # keep the hung logs for later reading
            if log.exists():
                log.rename(log.with_name(f"{log.stem}_hung{now:%m%d_%H%M}{log.suffix}"))
        kill_all()
        clients = sh("echo ps | nvidia-cuda-mps-control | tail -n +2")
        if clients:
            say(f"other MPS clients remain, MPS not restarted: {clients}")
        else:
            say("no MPS client left: restarting MPS (systemctl --user restart nvidia-mps)")
            sh("systemctl --user restart nvidia-mps")
            time.sleep(10)
        launch(a.role)
        for _ in range(40):  # the runner starts the three servers (about 5 min)
            time.sleep(30)
            if servers_up() or not runner_alive():
                break
        if servers_up():
            say("servers up again; runner relaunched")
        else:
            say(f"servers did not come up (runner alive: {runner_alive()}); giving up, see runs/e05_{a.role}.log")
            return


if __name__ == "__main__":
    main()
