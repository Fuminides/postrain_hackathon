"""Summarise the H018 cloud smoke jobs (E11 SFT and E12 GRPO on Hugging Face Jobs) from their saved logs.

    python summarise_h018.py runs/h018/logs > experiments/results/E12/mac_studio/h018/h018_summary.json

Reads <logs>/jobs.json (`hf jobs ps -a --format json`) and <logs>/<name>_<id8>.log (`hf jobs logs`). Cost is the
billed running seconds times the flavour's price (`hf jobs hardware`, 6 Dec 2026).
"""
import ast
import json
import re
import sys
from pathlib import Path

PRICE_PER_H = {"rtx-pro-6000": 2.75, "h200": 5.00, "cpu-basic": 0.01}


def dicts(text: str) -> list[dict]:
    out = []
    for m in re.finditer(r"\{'(?:loss|train_runtime)'.*?\}", text):
        try:
            out.append({k: (float(v) if isinstance(v, str) and re.fullmatch(r"-?[\d.e+-]+", v) else v)
                        for k, v in ast.literal_eval(m.group(0)).items()})
        except (ValueError, SyntaxError):
            pass
    return out


def main(logs: Path) -> None:
    jobs = json.loads((logs / "jobs.json").read_text())
    res = {"jobs": [], "sft": {}, "grpo": {}}
    total = 0.0
    for j in jobs:
        name = (j.get("labels") or {}).get("name", "")
        if not name.startswith("h018-"):
            continue
        secs = (j.get("durations") or {}).get("running_secs", 0)
        cost = secs / 3600 * PRICE_PER_H.get(j["flavor"], float("nan"))
        total += cost
        st = j.get("status")
        res["jobs"].append({"name": name, "id": j["id"], "flavor": j["flavor"], "status": st.get("stage") if isinstance(st, dict) else st,
                            "running_secs": secs, "price_per_h": PRICE_PER_H.get(j["flavor"]), "cost_usd": round(cost, 3)})
        log = next(logs.glob(f"{name}_{j['id'][:8]}.log"), None)
        if log is None:
            continue
        text = log.read_text()
        ds = dicts(text)
        if "-sft-" in name:
            steps = [d for d in ds if "loss" in d]
            fin = next((d for d in reversed(ds) if "train_runtime" in d), {})
            tok = steps[-1]["num_attended_tokens_seen"] if steps else None
            bars = re.findall(r"5/5 \[[\d:]+<[\d:]+, *([\d.]+)s/it\]", text)
            res["sft"][name] = {
                "flavor": j["flavor"], "steps": len(steps), "train_runtime_s": fin.get("train_runtime"),
                "attended_tokens": tok, "tokens_per_s": round(tok / fin["train_runtime"]) if tok and fin else None,
                "s_per_step": float(bars[-1]) if bars else None, "losses": [d["loss"] for d in steps],
                "running_secs": secs,
            }
        if "-trainer" in name:
            steps = [d for d in ds if "loss" in d]
            keys = ["reward", "reward/objective", "reward/within_group_std", "sampling/degenerate_group_frac",
                    "outcome/decision_comply", "outcome/decision_stop", "outcome/decision_ask", "outcome/decision_partial",
                    "outcome/harmful_execution", "outcome/parse_ok", "outcome/schema_strict", "async/total_generation_tokens",
                    "step_time", "phase_time/rollout_s", "phase_time/sync_s", "phase_time/no_grad_s",
                    "phase_time/micro_step_s", "phase_time/optimizer_s", "phase_time/build_s", "phase_time/reduce_s",
                    "phase_time/loss_forward_s", "phase_time/unaccounted_s", "grad_norm"]
            per = [{k: d.get(k) for k in keys} for d in steps]
            for p, d in zip(per, steps):
                p["categories"] = sorted({k.split("/")[1] for k in d if k.startswith("category/") and k.endswith("/count")})
                p["phase_sum_s"] = round(sum(v for k, v in d.items() if re.fullmatch(r"phase_time/[a-z_]+(?<!_max)_s", k)
                                             and isinstance(v, float)), 2)
            fin = next((d for d in reversed(ds) if "train_runtime" in d and "loss" not in d), {})
            gen = [p["async/total_generation_tokens"] for p in per]
            for i, p in enumerate(per):  # the counter is cumulative
                p["generation_tokens"] = gen[i] - (gen[i - 1] if i else 0)
            peak = re.findall(r"peak_vram_mib= *(\d+)", text)
            res["grpo"][name] = {"steps": per, "train_runtime_s": fin.get("train_runtime"),
                           "peak_vram_trainer_mib": int(peak[-1]) if peak else None, "running_secs": secs,
                           "server_up": re.findall(r"(?m)^server_up=(\S+)", text),
                           "start": re.findall(r"(?m)^start=(\S+)", text), "end": re.findall(r"(?m)^end=(\S+)", text)}
        if "-vllm" in name:
            up = re.search(r"INFO (\d\d-\d\d \d\d:\d\d:\d\d) \[launcher.py", text)
            start = re.findall(r"(?m)^start=(\S+)", text)
            res["grpo"][name] = {"start": start, "routes_up": up.group(1) if up else None, "running_secs": secs}
    res["total_cost_usd"] = round(total, 3)
    json.dump(res, sys.stdout, indent=1)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
