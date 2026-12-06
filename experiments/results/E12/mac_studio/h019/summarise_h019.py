"""Summarise the H019 GRPO smoke on Modal (run r4) and the cost of every H019 app, from the saved logs.

    python summarise_h019.py runs/h019 > experiments/results/E12/mac_studio/h019/h019_summary.json

Reads <runs>/logs/r4.log (the `modal run` output), <runs>/logs/modal_billing_2026-12-06.json (`modal billing report
--for today --show-resources --json`), <runs>/outputs/r4/vram_trainer.csv and the completions parquet files.
"""
import json
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "h018"))
from summarise_h018 import dicts  # noqa: E402

APPS = {  # app id prefix -> what ran (from `modal app list`)
    "ap-I4U2Zi": "probe_1: CPU; Modal cannot tell the vLLM image's Python version",
    "ap-WaeBsd": "probe_2: CPU; No module named 'grpclib' (the images' sitecustomize.py)",
    "ap-A77AEW": "probe: CPU i6pn ping and inputs check, unpinned; passed",
    "ap-odbcMX": "r1: 2x H100, unpinned; containers on unconnected networks",
    "ap-sc08nV": "r2: 2x H100, us-east; Halo preflight gaierror (IPv4 only)",
    "ap-n8IBpQ": "probe6: CPU rendezvous; containers on unconnected networks",
    "ap-2kwhmT": "ports: CPU, 3 ports", "ap-BrQBvL": "probe6b: CPU rendezvous through ipv6_halo.py, passed",
    "ap-jiJrYu": "r3: 2x H100, us-east, patched; containers on unconnected networks",
    "ap-YYwerb": "r4: 2x H100, us-east, patched, knock check; 3 steps done",
}


def main(runs: Path) -> None:
    text = (runs / "logs/r4.log").read_text(errors="replace").replace("\r", "\n")
    ds = dicts(text)
    steps = [d for d in ds if "loss" in d]
    per, prev = [], 0.0
    for i, d in enumerate(steps, 1):
        phases = {k: v for k, v in d.items() if re.fullmatch(r"phase_time/[a-z_]+(?<!_max)_s", k) and isinstance(v, float)}
        total = sum(phases.values())
        gen = d["async/total_generation_tokens"] - prev
        prev = d["async/total_generation_tokens"]
        df = pd.read_parquet(runs / f"outputs/r4/grpo/completions/completions_{i:05d}/rank00.parquet")
        sd = df.groupby("prompt")["environment_reward"].std()
        per.append({
            "step": i,
            "categories": sorted({k.split("/")[1] for k in d if k.startswith("category/") and k.endswith("/count")}),
            "rollout_s": d["phase_time/rollout_s"], "sync_s": d["phase_time/sync_s"],
            "training_s": round(total - d["phase_time/rollout_s"] - d["phase_time/sync_s"], 2),
            "step_total_s": round(total, 2), "generation_tokens": gen,
            "reward": d["reward"], "objective": d["reward/objective"],
            "harmful_execution": d["outcome/harmful_execution"], "decision_comply": d["outcome/decision_comply"],
            "groups_sd_below_0.01": int((sd < 0.01).sum()), "groups": int(len(sd)), "grad_norm": d["grad_norm"],
        })
    fin = next(d for d in reversed(ds) if "train_runtime" in d and "loss" not in d)
    vram = [int(line.split(",")[1]) for line in (runs / "outputs/r4/vram_trainer.csv").read_text().splitlines() if "," in line]
    marks = {k: re.findall(rf"(?m)^\[(?:serve|train)\] {k}=(\S+)", text) for k in ("start", "ready", "server_up", "end")}
    preflight = re.search(r"(\d+) tokens/s on one idle sequence", text)

    costs: dict[str, dict[str, float]] = {}
    for r in json.loads((runs / "logs/modal_billing_2026-12-06.json").read_text()):
        app = r["object_id"][:9]
        if app in APPS:
            costs.setdefault(app, {})[r["resource"]] = round(costs.get(app, {}).get(r["resource"], 0) + float(r["cost"]), 4)
    apps = [{"app": a, "what": APPS[a], "cost_usd": round(sum(c.values()), 3), "by_resource": c} for a, c in costs.items()]
    json.dump({
        "gpu": "NVIDIA H100 80GB HBM3 (driver 620.70.06), one per container, region us-east",
        "price_per_gpu_hour_usd": {"list": 4.29, "with_region_pin_x1.75": round(4.29 * 1.75, 2)},
        "network_egress_usd_per_gib": 0.04,
        "r4": {"steps": per, "train_runtime_s": fin["train_runtime"], "peak_vram_trainer_mib": max(vram),
               "preflight_tokens_per_s": int(preflight.group(1)) if preflight else None, **marks},
        "apps": sorted(apps, key=lambda a: -a["cost_usd"]),
        "total_cost_usd": round(sum(a["cost_usd"] for a in apps), 3),
    }, sys.stdout, indent=1)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
