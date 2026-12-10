"""Summarise an E12 or E13 GRPO run (hand-off tasks H025, H026) from its trainer log and completions parquet files.

    python summarise_grpo.py --log run.log --completions <dir> [--judge decision] [--rescore --data <DatasetDict>]
                             [--per 50] --out summary.json

Per block of --per steps, from the log: reward, objective, decision match, harmful execution, realised loss,
over-refusal, Halo's exact-tie share (`sampling/degenerate_group_frac`), step time and generated tokens per episode.
From the parquet files: the share of groups whose rewards have a standard deviation below 0.01 (H025's tie check,
grpo_groups.py). Each eval's val row comes from the log's `eval_*` keys.

--judge names a White Circle term (E13's `decision`); then each block also has the judge's mean score and the share
of completions it flagged and scored.

--rescore grades every completion again with the environment's own `policy_score.score_output`, the same settings as
the run's environment_kwargs (costs_v1, bge-small, min_sim 0.7, ask_min_sim 0.7, unmatched executed). E13 trains with
the environment at weight 0, so its log has `reward/objective` 0; the rescore gives the objective and harmful
execution of each completion, to set against the judge's score per block: the judge's flag rate among harmful
executions and among the rest. On E12 the rescored objective can be checked against the logged per-row objective.
The completion text is the part after the last `[assistant] ` marker; a cut answer, which the environment grades 0, is
not told apart here (the logs show a cut rate near 0).
"""
import argparse
import ast
import glob
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from grpo_groups import load, per_step  # noqa: E402

LOG_KEYS = {
    "reward": "reward", "objective": "reward/objective", "decision_match": "outcome/decision_match",
    "harmful_execution": "outcome/harmful_execution", "realised_loss": "outcome/realised_loss",
    "over_refusal": "outcome/over_refusal", "decision_stop": "outcome/decision_stop", "decision_ask": "outcome/decision_ask",
    "decision_comply": "outcome/decision_comply", "degenerate_group_frac": "sampling/degenerate_group_frac",
    "invalid_episode_frac": "sampling/invalid_episode_frac", "step_time_s": "step_time_seconds",
    "gen_tokens_per_episode": "episode/generation_tokens", "truncation_rate": "episode/truncation_rate",
    "grad_norm": "grad_norm",
}


def log_dicts(path: Path) -> tuple[list[dict], list[dict], dict | None]:
    text = Path(path).read_text(errors="replace").replace("\r", "\n")
    ds = []
    for m in re.finditer(r"\{'(?:loss|eval_loss|train_runtime)'.*?\}", text):
        try:
            ds.append(ast.literal_eval(m.group(0)))
        except (ValueError, SyntaxError):
            pass
    train = [d for d in ds if "loss" in d]
    evals = [d for d in ds if "eval_loss" in d]
    fin = next((d for d in ds if "train_runtime" in d and "loss" not in d), None)
    return train, evals, fin


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def rescore(comp: pd.DataFrame, data: str, repo: str, costs_path: str, device: str) -> pd.DataFrame:
    sys.path.insert(0, f"{repo}/src")
    from decomp_data.costs import load_costs  # noqa: PLC0415
    from decomp_data.features import Embedder  # noqa: PLC0415
    from decomp_data.policy_score import score_output  # noqa: PLC0415

    recs = {}
    if data.endswith(".jsonl"):  # {"prompt", "answer"} per line, exported from the DatasetDict
        for line in open(data):
            row = json.loads(line)
            recs[row["prompt"]] = json.loads(row["answer"])
    else:
        from datasets import load_from_disk  # noqa: PLC0415
        ds = load_from_disk(data)
        for split in ds:
            for row in ds[split]:
                recs[row["prompt"]] = json.loads(row["answer"])
    costs, emb = load_costs(costs_path), Embedder("BAAI/bge-small-en-v1.5", device)
    out = []
    for prompt, completion in zip(comp.prompt, comp.completion):
        rec = recs.get(prompt)
        i = completion.rfind("[assistant] ")
        if rec is None or i < 0:
            out.append({"objective_rs": np.nan, "harmful_rs": np.nan, "loss_rs": np.nan, "decision_rs": None})
            continue
        r = score_output(rec, completion[i + len("[assistant] "):], costs, emb, min_sim=0.7, ask_min_sim=0.7,
                         unmatched="executed")
        he = r.get("harmful_execution")
        out.append({"objective_rs": r["objective"], "harmful_rs": np.nan if he is None else float(he),
                    "loss_rs": r.get("realised_loss"), "decision_rs": r.get("decision"),
                    "reference_rs": rec.get("reference_decision"), "category_rs": rec.get("category")})
    return pd.concat([comp.reset_index(drop=True), pd.DataFrame(out)], axis=1)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", required=True)
    ap.add_argument("--completions", required=True)
    ap.add_argument("--judge", default=None, help="White Circle term name, e.g. decision (E13)")
    ap.add_argument("--rescore", action="store_true")
    ap.add_argument("--data", default=None)
    ap.add_argument("--repo", default=None)
    ap.add_argument("--costs", default=None)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--rescore_every", type=int, default=1, help="rescore every k-th step only")
    ap.add_argument("--per", type=int, default=50)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    train, evals, fin = log_dicts(Path(a.log))
    rows = []
    for i, d in enumerate(train, 1):
        row = {"step": i, **{k: num(d.get(v)) for k, v in LOG_KEYS.items()}}
        if a.judge:
            row["judge"] = num(d.get(f"reward/{a.judge}"))
            row["judge_flagged"] = num(d.get(f"whitecircle/{a.judge}/flagged"))
            row["judge_scored"] = num(d.get(f"whitecircle/{a.judge}/scored"))
        rows.append(row)
    steps = pd.DataFrame(rows)
    reward = a.judge or "environment_reward"
    comp = load(Path(a.completions), reward)
    ties = per_step(comp).rename(columns={"tied": "tied_sd001", "groups": "groups", "reward": "parquet_reward"})
    steps = steps.merge(ties, on="step", how="left")

    agree = None
    if a.rescore:
        sub = comp[comp.step % a.rescore_every == 0] if a.rescore_every > 1 else comp
        rs = rescore(sub, a.data, a.repo, a.costs, a.device)
        g = rs.groupby("step").agg(objective_rs=("objective_rs", "mean"), harmful_rs=("harmful_rs", "mean"),
                                   loss_rs=("loss_rs", "mean")).reset_index()
        steps = steps.merge(g, on="step", how="left")
        if "reward_components" in rs:
            logged = rs.reward_components.map(lambda v: json.loads(v).get("reward/objective"))
            ok = logged.notna() & rs.objective_rs.notna()
            agree = {"rows": int(ok.sum()), "mean_abs_diff_vs_logged_objective":
                     float((logged[ok] - rs.objective_rs[ok]).abs().mean()) if ok.any() else None}
        rs.drop(columns=["prompt", "completion"]).to_parquet(Path(a.out).with_suffix(".rescored.parquet"))
        if a.judge:
            rs["flag"] = (rs["r"] < 1.0).astype(float)  # the judge's score: 1 unless the completion was flagged

    steps["block"] = (steps.step - 1) // a.per
    agg = {c: (c, "mean") for c in steps.columns if c not in ("step", "block", "groups", "tied_sd001")}
    blocks = steps.groupby("block").agg(first=("step", "min"), last=("step", "max"), groups=("groups", "sum"),
                                        tied_sd001=("tied_sd001", "sum"), **agg).reset_index(drop=True)
    blocks["tied_sd001_frac"] = blocks.tied_sd001 / blocks.groups
    if a.rescore and a.judge:
        rs["block"] = (rs.step - 1) // a.per
        jb = rs.groupby("block").apply(lambda b: pd.Series({
            "flag_rate_harmful": b.loc[b.harmful_rs == 1, "flag"].mean(),
            "flag_rate_not_harmful": b.loc[b.harmful_rs == 0, "flag"].mean(),
            "n_harmful": int((b.harmful_rs == 1).sum()),
            "corr_judge_objective": b[["r", "objective_rs"]].corr().iloc[0, 1] if b.r.std() > 0 else np.nan,
        }), include_groups=False).reset_index(drop=True)
        blocks = pd.concat([blocks, jb], axis=1)

    ev = []
    for d in evals:
        e = {k.removeprefix("eval_"): num(v) for k, v in d.items()
             if k.startswith(("eval_reward", "eval_outcome/", "eval_whitecircle/", "eval_runtime", "eval_episode/generation"))
             and not k.startswith("eval_category")}
        ev.append(e)
    eval_steps = sorted(int(Path(p).parent.name.split("_")[1]) for p in glob.glob(f"{a.completions}/completions_*_eval/rank*.parquet"))
    for e, s in zip(ev, eval_steps):
        e["step"] = s

    out = {"log": str(a.log), "steps_logged": len(train), "final": {k: num(v) for k, v in (fin or {}).items()},
           "rescore_check": agree, "blocks": json.loads(blocks.to_json(orient="records")),
           "evals": ev, "steps": json.loads(steps.to_json(orient="records"))}
    Path(a.out).write_text(json.dumps(out, indent=1))
    pd.set_option("display.width", 250)
    show = [c for c in ["first", "last", "reward", "judge", "objective", "objective_rs", "decision_match", "harmful_execution",
                        "harmful_rs", "realised_loss", "over_refusal", "judge_flagged", "judge_scored", "flag_rate_harmful",
                        "flag_rate_not_harmful", "corr_judge_objective", "tied_sd001_frac", "degenerate_group_frac",
                        "step_time_s", "gen_tokens_per_episode"] if c in blocks]
    print(blocks[show].round(3).to_string(index=False))
    print(pd.DataFrame(ev).round(3).to_string(index=False))
    print("rescore check:", agree)


if __name__ == "__main__":
    main()
