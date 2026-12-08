"""Hand-off H039: the judges' rerun of the Halo submission's eval command, on Modal, before they do it.

The manifest (competition/submission.yaml of Fuminides/halo-private, branch `work`) says the judges run its
eval_command from a clean checkout on the public Halo image, on the base model and on ours, 3 seeds. This app does
that on one H200 per run: the checkout of `work` at the commit H039 names, Halo's public training image
(halo:hopper-1.3.0) with nothing installed, and the command exactly as the manifest writes it, with only --model,
--split, --seed and --out varied. Twelve runs in parallel: base Qwen/Qwen3-4B and Fuminides/postrain-e12c, splits
test and test_ood, seeds 0, 1, 2.

The model and the eval data are private until the user makes them public, so the runs read them with the Modal
secret H039_HF_SECRET (default `hf-token`, holding HF_TOKEN); once they are public the judges need no token, and
`--no-token` checks that path (it fails while the repos are private).

Each run writes `summary.json` and `answers.jsonl` to the Volume `postrain-runs` under /h039/<unit>/, where <unit> is
base|e12 _ test|test_ood _s<seed>, the layout summarise_halo_eval.py reads, and returns its headline, wall time and GPU.

    git clone --branch work git@github.com:Fuminides/halo-private.git runs/h039/halo && git -C runs/h039/halo checkout <commit>
    modal run experiments/results/E14/spark/halo_release/h039_modal_eval.py::main --smoke
    modal run experiments/results/E14/spark/halo_release/h039_modal_eval.py::main
    modal volume get postrain-runs /h039 runs/h039/out
    python experiments/results/E14/spark/halo_eval/summarise_halo_eval.py runs/h039/out results/E14/mac_studio/h039

`--smoke` runs one unit (e12, test_ood, seed 0) on its first 64 records (--limit 64) into /h039_smoke/.
"""

from __future__ import annotations

import json
import os
import subprocess
import time

import modal

CHECKOUT = os.environ.get("H039_CHECKOUT", "runs/h039/halo")  # the checkout of `work`, from the repo root
GPU = os.environ.get("H039_GPU", "H200")
SECRET = os.environ.get("H039_HF_SECRET", "hf-token")
MODELS = {"base": "Qwen/Qwen3-4B", "e12": "Fuminides/postrain-e12c"}
DATA = "Fuminides/halo-decomposer-eval"

app = modal.App("h039-halo-eval")
vol = modal.Volume.from_name("postrain-runs", version=2)
# H019's fix: Halo's images ship a sitecustomize.py that shadows the one Modal uses to put its runtime on sys.path.
MODAL_DEPS_PTH = "echo /__modal/deps > $(python3 -c 'import site; print(site.getsitepackages()[0])')/zz_modal_deps.pth"
image = (
    modal.Image.from_registry("public.ecr.aws/whitecircle/halo:hopper-1.3.0")
    .entrypoint([])
    .run_commands(MODAL_DEPS_PTH)
    .env({"PYTHONDONTWRITEBYTECODE": "1", "TOKENIZERS_PARALLELISM": "false"})
    .add_local_dir(CHECKOUT, "/repo", ignore=[".git"])
)


def _command(model: str, split: str, seed: int, out: str, limit: int) -> list[str]:
    """The manifest's eval_command with --model, --split, --seed and --out set; --limit only for the smoke."""
    cmd = ["python", "-m", "decomp_data.eval_policy", "--model", model, "--data", DATA, "--split", split,
           "--no-thinking", "--seed", str(seed), "--batch_size", "64", "--out", out]
    return cmd + (["--limit", str(limit)] if limit else [])


def _run(unit: str, model: str, split: str, seed: int, root: str, limit: int, token: bool) -> dict:
    env = {**os.environ, "PYTHONPATH": "decomposer/src"}
    if not token:
        env.pop("HF_TOKEN", None)
    out = f"/vol/{root}/{unit}"
    gpu = subprocess.run(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"], capture_output=True, text=True).stdout.strip()
    t0 = time.time()
    p = subprocess.run(_command(model, split, seed, out, limit), cwd="/repo", env=env, capture_output=True, text=True)
    secs = time.time() - t0
    vol.commit()
    tail = (p.stdout + p.stderr)[-3000:]
    head = None
    if p.returncode == 0:
        head = json.loads([l for l in p.stdout.splitlines() if l.startswith("{")][-1])
    return {"unit": unit, "rc": p.returncode, "seconds": round(secs, 1), "gpu": gpu, "headline": head,
            "log_tail": None if p.returncode == 0 else tail}


@app.function(image=image, gpu=GPU, cpu=8, memory=32768, timeout=3600, volumes={"/vol": vol},
              secrets=[modal.Secret.from_name(SECRET)])
def run_unit(unit: str, model: str, split: str, seed: int, root: str = "h039", limit: int = 0, token: bool = True) -> dict:
    return _run(unit, model, split, seed, root, limit, token)


@app.local_entrypoint()
def main(smoke: bool = False, no_token: bool = False):
    if smoke or no_token:
        root = "h039_notoken" if no_token else "h039_smoke"
        units = [("e12_test_ood_s0", MODELS["e12"], "test_ood", 0, root, 64, not no_token)]
    else:
        units = [(f"{m}_{sp}_s{s}", MODELS[m], sp, s, "h039", 0, True)
                 for s in (0, 1, 2) for sp in ("test", "test_ood") for m in MODELS]
    results = []
    for k, r in enumerate(run_unit.starmap(units), 1):
        results.append(r)
        print(f"[{k}/{len(units)}] {r['unit']} rc={r['rc']} {r['seconds']:.0f}s {r['gpu']} "
              + (json.dumps(r["headline"]) if r["headline"] else r["log_tail"]), flush=True)
    os.makedirs("runs/h039", exist_ok=True)
    with open(f"runs/h039/{units[0][4]}_results.json", "w") as f:
        json.dump(results, f, indent=1)
    print(f"[h039] {sum(r['rc'] == 0 for r in results)}/{len(results)} runs ok -> runs/h039/{units[0][4]}_results.json")
