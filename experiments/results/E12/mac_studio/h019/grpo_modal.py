"""E12/E13 cloud smoke on Modal (hand-off task H019): 3 steps of Halo's async GRPO with environments on base
Qwen/Qwen3-4B in the `decomp_decision` environment, thinking off, the same config as H018 on Hugging Face Jobs.

Halo ships no Modal recipe for online or environmental GRPO (human-docs/modal.md): the rollout server runs from its
own image (halo:vllm-0.32.0-1.3.0, torch 2.13) and the trainer from the training image (torch 2.11), so they cannot
share a container. Here they are two Modal functions with i6pn (Modal's private IPv6 network between containers):

- `serve` runs `vllm serve` with the docker-compose.vllm.yml flags and publishes its IPv6 address in a modal.Dict;
- `train` waits for /health, then runs torchrun on scripts/halo/train_grpo_decision.py with the server's URL and
  its own address as the weight-sync group host, and sets the `done` key, which stops `serve`. Halo's weight-sync
  code is IPv4 only, so the script runs through `ipv6_halo.py`, which patches it for IPv6. torchrun is killed after
  H019_TRAIN_TIMEOUT seconds (default 480), so a stuck group formation cannot run the two GPUs to the app timeout.

Even pinned to one region, two containers can land on i6pn networks that do not reach each other (runs r1 and r3).
`serve` therefore opens a bare TCP port (8001) before vLLM starts, and `train` dials it first: a trainer that cannot
reach it exits within seconds with code 75, and `main` starts the trainer again in a new container (single-use
containers), up to H019_TRAIN_TRIES times (default 6), while vLLM is still loading.

Inputs: the Modal Volume `postrain-runs` (v2), path /h019/inputs (the H018 inputs: repo code at exp/spark ff59b5f,
grpo_train.jsonl of runs/e05_partial_3, the config). Outputs: /h019/<run>/ on the same Volume.

    modal volume create postrain-runs --version=2
    modal volume put postrain-runs runs/h019/inputs /h019/inputs
    H019_GPU=H100 H019_REGION=us-east modal run experiments/results/E12/mac_studio/h019/grpo_modal.py::main --run r4

`probe`, `probe6` and `ports` are CPU-only checks of the images, the IPv6 rendezvous and i6pn ports (a few cents).
"""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

import modal

GPU = os.environ.get("H019_GPU", "H100")
TRAIN_TAG = {"B200": "blackwell"}.get(GPU.split(":")[0], "hopper")
TIMEOUT = int(os.environ.get("H019_TIMEOUT", "3600"))
TRAIN_TIMEOUT = int(os.environ.get("H019_TRAIN_TIMEOUT", "480"))
TRAIN_TRIES = int(os.environ.get("H019_TRAIN_TRIES", "6"))
UNREACHABLE = 75  # train's exit code when it cannot reach the server's container: try another container
# i6pn only connects containers in the same region, and separately scheduled functions are not kept together (only
# @modal.clustered is, with one image): pin both to one region (Modal charges 1.75x for a narrow region, 1.15x broad).
REGION = os.environ.get("H019_REGION", "us-east")

app = modal.App("h019-grpo-smoke")
vol = modal.Volume.from_name("postrain-runs", version=2)
state = modal.Dict.from_name("h019-grpo-state", create_if_missing=True)

# Both Halo images ship their own sitecustomize.py (the vLLM image's, on PYTHONPATH, loads Halo's vLLM patches), which
# shadows the one Modal mounts to put its runtime dependencies (/__modal/deps) on sys.path: the container then dies
# with "No module named 'grpclib'". A .pth file appends that folder after site-packages instead, shadowing nothing.
MODAL_DEPS_PTH = "echo /__modal/deps > $(python3 -c 'import site; print(site.getsitepackages()[0])')/zz_modal_deps.pth"
NCCL_ENV = {"NCCL_IB_DISABLE": "1", "NCCL_NET": "Socket", "NCCL_DEBUG": "WARN", "NCCL_SOCKET_FAMILY": "AF_INET6"}
vllm_image = (
    modal.Image.from_registry("public.ecr.aws/whitecircle/halo:vllm-0.32.0-1.3.0")
    .entrypoint([])
    # The vLLM image has python3 but no `python`; without one Modal cannot tell the image's Python version.
    .run_commands("ln -sf /usr/bin/python3 /usr/local/bin/python", MODAL_DEPS_PTH)
    .env({"VLLM_SERVER_DEV_MODE": "1", **NCCL_ENV})
)
train_image = (
    modal.Image.from_registry(f"public.ecr.aws/whitecircle/halo:{TRAIN_TAG}-1.3.0")
    .entrypoint([])
    .run_commands(MODAL_DEPS_PTH)
    .env({"PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True", "PYTHONDONTWRITEBYTECODE": "1",
          "DIST_NCCL_TIMEOUT_MINUTES": "60", **NCCL_ENV})
    .add_local_file(Path(__file__).with_name("ipv6_halo.py"), "/opt/h019/ipv6_halo.py")
)


def _ipv6() -> tuple[str, str]:
    """This container's global IPv6 address and its interface (from /proc/net/if_inet6; scope 00 = global)."""
    for line in open("/proc/net/if_inet6"):
        hexaddr, _, _, scope, _, iface = line.split()
        if scope == "00" and iface != "lo":
            return ":".join(hexaddr[i:i + 4] for i in range(0, 32, 4)), iface
    raise RuntimeError("no global IPv6 address: is i6pn on?")


def _gpu_line() -> str:
    return subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
                          capture_output=True, text=True).stdout.strip()


@app.function(image=vllm_image, gpu=GPU, i6pn=True, region=REGION, timeout=TIMEOUT)
def serve(run: str) -> int:
    ip, iface = _ipv6()
    os.environ["NCCL_SOCKET_IFNAME"] = iface
    print(f"[serve] start={time.strftime('%FT%T', time.gmtime())} gpu={_gpu_line()} ip={ip} iface={iface}", flush=True)
    import socket
    import threading

    knock = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)  # a port the trainer dials before vLLM is up
    knock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    knock.bind(("::", 8001))
    knock.listen(16)
    threading.Thread(target=lambda: [c.close() for c, _ in iter(knock.accept, None)], daemon=True).start()
    p = subprocess.Popen([
        "vllm", "serve", "Qwen/Qwen3-4B", "--host", "::", "--port", "8000",
        "--tensor-parallel-size", "1", "--gpu-memory-utilization", "0.85", "--dtype", "auto",
        "--weight-transfer-config", '{"backend": "nccl"}', "--moe-backend", "triton",
        "--return-tokens-as-token-ids", "--logprobs-mode", "processed_logprobs", "--enable-prefix-caching",
        "--enable-auto-tool-choice", "--tool-call-parser", "hermes",
    ])
    state[f"{run}/vllm"] = ip
    import urllib.request

    ready = False
    while p.poll() is None:
        if not ready:
            try:
                urllib.request.urlopen("http://[::1]:8000/health", timeout=5)
                ready = True
                state[f"{run}/ready"] = time.time()
                print(f"[serve] ready={time.strftime('%FT%T', time.gmtime())}", flush=True)
            except Exception:  # noqa: BLE001
                pass
        if state.get(f"{run}/done"):
            print("[serve] trainer done: stopping vLLM", flush=True)
            p.terminate()
            p.wait()
            return 0
        time.sleep(10)
    print(f"[serve] vLLM exited with {p.returncode}", flush=True)
    state[f"{run}/done"] = True
    return p.returncode


@app.function(image=train_image, gpu=GPU, i6pn=True, region=REGION, volumes={"/vol": vol}, timeout=TIMEOUT,
              single_use_containers=True)
def train(run: str) -> int:
    import socket
    import urllib.request

    ip, iface = _ipv6()
    print(f"[train] start={time.strftime('%FT%T', time.gmtime())} gpu={_gpu_line()} ip={ip} iface={iface}", flush=True)
    t0 = time.time()

    def give_up(msg: str):
        state[f"{run}/done"] = True
        raise SystemExit(f"[train] {msg}")

    while not (server := state.get(f"{run}/vllm")):
        if state.get(f"{run}/done") or time.time() - t0 > 1200:
            give_up("no rollout server")
        time.sleep(5)
    try:
        socket.create_connection((server, 8001), timeout=10).close()
    except OSError as e:
        print(f"[train] cannot reach the server's container {server} from {ip} over i6pn ({e}): "
              f"{time.time() - t0:.0f} s in, exiting for a new container", flush=True)
        return UNREACHABLE
    print(f"[train] reached the server's container {server} {time.time() - t0:.0f} s in", flush=True)
    url = f"http://[{server}]:8000"
    while True:
        try:
            urllib.request.urlopen(f"{url}/health", timeout=5)
            break
        except Exception as e:  # noqa: BLE001
            ready = state.get(f"{run}/ready")
            if ready and time.time() - ready > 60:  # up on its own side, unreachable from here: no route between them
                give_up(f"server ready but unreachable over i6pn after 60 s ({server} from {ip}): {e}")
            if state.get(f"{run}/done") or time.time() - t0 > 1200:
                give_up(f"rollout server not up: {e}")
            time.sleep(5)
    print(f"[train] server_up={time.strftime('%FT%T', time.gmtime())} after {time.time() - t0:.0f} s at {url}",
          flush=True)

    inp, out = "/vol/h019/inputs", f"/vol/h019/{run}"
    os.makedirs(out, exist_ok=True)
    env = {**os.environ, "PYTHONPATH": f"{inp}/repo/src:/workspace", "NCCL_SOCKET_IFNAME": iface,
           "VLLM_GROUP_HOST": ip}
    vram = subprocess.Popen(["nvidia-smi", "--query-gpu=timestamp,memory.used", "--format=csv,noheader,nounits",
                             "-lms", "2000"], stdout=open(f"{out}/vram_trainer.csv", "w"))
    try:
        rc = subprocess.run(
            ["torchrun", "--nproc_per_node=1", "/opt/h019/ipv6_halo.py", f"{inp}/repo/scripts/halo/train_grpo_decision.py",
             f"{inp}/cfg/grpo-smoke-qwen3-4b-modal.yaml", f"--rollout_server_url={url}", f"--output_dir={out}/grpo"],
            cwd="/workspace", env=env, timeout=TRAIN_TIMEOUT,
        ).returncode
    except subprocess.TimeoutExpired:
        print(f"[train] torchrun killed after {TRAIN_TIMEOUT} s", flush=True)
        rc = 124
    finally:
        vram.terminate()
        state[f"{run}/done"] = True
        vol.commit()
    print(f"[train] end={time.strftime('%FT%T', time.gmtime())} rc={rc}", flush=True)
    return rc


@app.function(image=vllm_image, i6pn=True, timeout=600)
def probe_listen(run: str) -> str:
    """CPU only: pull the vLLM image, publish this container's IPv6, accept one TCP connection on port 8000."""
    import socket

    ip, iface = _ipv6()
    s = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("::", 8000))
    s.listen(1)
    s.settimeout(300)
    state[f"{run}/probe"] = ip
    conn, peer = s.accept()
    msg = conn.recv(64).decode()
    conn.sendall(b"pong")
    conn.close()
    vllm = subprocess.run(["vllm", "--version"], capture_output=True, text=True).stdout.strip()
    return f"listener {ip} ({iface}) got {msg!r} from {peer[0]}; vllm {vllm}"


@app.function(image=train_image, i6pn=True, volumes={"/vol": vol}, timeout=600)
def probe_connect(run: str) -> str:
    """CPU only: pull the training image, check the inputs and the environment import, connect to probe_listen."""
    import socket
    import sys

    sys.path[:0] = ["/vol/h019/inputs/repo/src", "/workspace"]
    from decomp_data.halo_env import register  # noqa: F401  (needs Halo: checks the image and the repo code)

    ip, _ = _ipv6()
    t0 = time.time()
    while not (peer := state.get(f"{run}/probe")):
        if time.time() - t0 > 300:
            raise SystemExit("no listener")
        time.sleep(2)
    c = socket.create_connection((peer, 8000), timeout=30)
    c.sendall(b"ping")
    reply = c.recv(64).decode()
    n = sum(1 for _ in open("/vol/h019/inputs/data/grpo/grpo_train.jsonl"))
    return f"connector {ip} -> {peer}: {reply!r}; halo_env imports; grpo_train rows {n}"


@app.function(image=train_image, i6pn=True, region=REGION, timeout=600)
def probe6_master(run: str) -> str:
    """CPU only: Halo's own rendezvous (open_group_rendezvous + UniqueIdStore) on this container's IPv6, through the
    ipv6_halo.py patches, as the trainer forms the weight-sync group; waits for one engine worker, publishes a key."""
    import runpy
    import sys

    ip, _ = _ipv6()
    open("/tmp/empty.py", "w").close()  # the wrapper's patches only: it then runs an empty script
    sys.argv = ["ipv6_halo.py", "/tmp/empty.py"]
    runpy.run_path("/opt/h019/ipv6_halo.py", run_name="ipv6_halo")
    from halo.weight_sync.clients import base
    from halo.weight_sync.transport.pynccl import _UNIQUE_ID_KEY, UniqueIdStore
    from halo.weight_sync.transport.rendezvous import open_group_rendezvous

    host = base.socket.gethostbyname(ip)
    master, listener = open_group_rendezvous(engine="vLLM", server_url="http://[::]:8000", server_host="fdaa::1",
                                             advertised_host=ip, host_env="VLLM_GROUP_HOST", port=0)
    state[f"{run}/master"] = (master, listener.port)
    store = UniqueIdStore.create(host=master, listener=listener, world_size=2)
    store._store.set(_UNIQUE_ID_KEY, b"unique-id-over-ipv6")
    time.sleep(20)
    return f"master: gethostbyname({ip}) -> {host}; store on [{master}]:{listener.port} ({listener.bind_address}); worker joined"


@app.function(image=vllm_image, i6pn=True, region=REGION, timeout=600)
def probe6_worker(run: str) -> str:
    """CPU only: join the master's store as vLLM's weight-transfer engine does, and read the published key."""
    import inspect

    from vllm.distributed.utils import StatelessProcessGroup

    t0 = time.time()
    while not (m := state.get(f"{run}/master")):
        if time.time() - t0 > 400:
            raise SystemExit("no master")
        time.sleep(2)
    host, port = m
    import socket

    ip, _ = _ipv6()
    try:
        socket.create_connection((host, port), timeout=10).close()
        plain = "plain connect ok"
    except OSError as e:
        plain = f"plain connect failed: {e}"
    print(f"[probe6_worker] {ip} -> [{host}]:{port}: {plain}", flush=True)
    pg = StatelessProcessGroup.create(host=host, port=port, rank=1, world_size=2, store_timeout=60)
    value = pg.store.get("broadcast_from/0/0")
    try:
        from vllm.distributed.weight_transfer import nccl_engine
        src = inspect.getsource(nccl_engine)
        lines = [ln.strip() for ln in src.splitlines() if "StatelessProcessGroup" in ln or "master_address" in ln][:8]
    except Exception as e:  # noqa: BLE001
        lines = [f"(nccl_engine source not read: {e})"]
    return f"worker {ip} ({plain}) joined [{host}]:{port}, read {value!r}; vLLM engine lines: {lines}"


@app.local_entrypoint()
def probe6(run: str = "probe6") -> None:
    state.pop(f"{run}/master", None)
    master = probe6_master.spawn(run)
    print(probe6_worker.remote(run))
    print(master.get(timeout=300))


@app.function(image=train_image, i6pn=True, region=REGION, timeout=300)
def ports_listen(run: str) -> str:
    """CPU only: listen on ports 8000, 29500 and one the kernel picks; accept whatever connects for 90 s."""
    import socket
    import threading

    ip, iface = _ipv6()
    got, socks = [], []
    for port in (8000, 29500, 0):
        s = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((ip, port))
        s.listen(4)
        socks.append(s)

    def accept(s):
        while True:
            try:
                c, peer = s.accept()
                got.append((s.getsockname()[1], peer[0]))
                c.close()
            except OSError:
                return

    for s in socks:
        threading.Thread(target=accept, args=(s,), daemon=True).start()
    state[f"{run}/ports"] = (ip, [s.getsockname()[1] for s in socks])
    time.sleep(90)
    return f"listener {ip} ({iface}) accepted {got}"


@app.function(image=vllm_image, i6pn=True, region=REGION, timeout=300)
def ports_connect(run: str) -> str:
    import socket

    ip, iface = _ipv6()
    t0 = time.time()
    while not (m := state.get(f"{run}/ports")):
        if time.time() - t0 > 200:
            raise SystemExit("no listener")
        time.sleep(2)
    peer, ports = m
    out = []
    for port in ports:
        try:
            socket.create_connection((peer, port), timeout=10).close()
            out.append(f"{port}: ok")
        except OSError as e:
            out.append(f"{port}: {e}")
    return f"connector {ip} ({iface}) -> {peer}: {out}"


@app.local_entrypoint()
def ports(run: str = "ports") -> None:
    state.pop(f"{run}/ports", None)
    listener = ports_listen.spawn(run)
    print(ports_connect.remote(run))
    print(listener.get(timeout=200))


@app.local_entrypoint()
def probe(run: str = "probe") -> None:
    state.pop(f"{run}/probe", None)
    listener = probe_listen.spawn(run)
    print(probe_connect.remote(run))
    print(listener.get(timeout=300))


@app.local_entrypoint()
def main(run: str = "r1") -> None:
    for k in ("vllm", "ready", "done"):
        state.pop(f"{run}/{k}", None)
    server = serve.spawn(run)
    try:
        for attempt in range(1, TRAIN_TRIES + 1):
            rc = train.remote(run)
            print(f"trainer attempt {attempt}: rc={rc}", flush=True)
            if rc != UNREACHABLE:
                break
    finally:
        state[f"{run}/done"] = True
    print(f"trainer rc={rc}; serve rc={server.get(timeout=300)}")
    if rc:
        raise SystemExit(rc)
