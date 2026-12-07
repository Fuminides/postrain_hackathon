"""Tied groups and rewards per step from Halo's completions parquet files (hand-off tasks H025 and H026).

    python grpo_groups.py <completions dir> [--reward environment_reward|<term name>] [--steps 1-20] [--per 50]
                          [--log run.log]

<completions dir> holds completions_000NN/rank00.parquet (Halo's save_completions), one file per training step, with
one row per episode: step, prompt, completion, environment_reward, reward_components, reward_details, advantage.
The eval files (completions_000NN_eval/) are left out: their groups have one episode each.

The early check of H025 (decided before any E12 number): a group (the 8 episodes of one prompt) is tied when the
standard deviation of its 8 rewards is below 0.01, as in H018. Pooled over steps 1-20 (320 groups at 16 prompts per
step); the run stops if more than 70% are tied.

--reward picks the reward a group is judged on: the total (`environment_reward`, E12's) or one term of
reward_components, given by its name with or without the `reward/` prefix (E13's judge term is `reward/decision`).

--log reads the trainer's log for, per step, Halo's `sampling/degenerate_group_frac` (exact ties, what
drop_degenerate_groups masks), `sampling/invalid_episode_frac` and, for a White Circle term, the share of episodes
the judge scored (`whitecircle/<term>/scored`). A failed judge call is stored as 0 in the parquet, like a flag, so
the gate only counts the steps whose scored share is at least 0.95 when the log has one.
"""
import argparse
import ast
import glob
import json
import re
from pathlib import Path

import pandas as pd

SCORED_MIN = 0.95


def reward_column(df: pd.DataFrame, name: str) -> pd.Series:
    if name in df.columns:
        return df[name].astype(float)
    keys = [name, f"reward/{name}"]

    def term(v):
        d = json.loads(v) if isinstance(v, str) else v
        for k in keys:
            if k in d:
                return float(d[k])
        raise KeyError(f"no reward component {keys} in {sorted(d)}")

    return df["reward_components"].map(term)


def load(root: Path, reward: str) -> pd.DataFrame:
    files = [f for f in sorted(glob.glob(f"{root}/completions_*/rank*.parquet")) if "_eval" not in Path(f).parent.name]
    parts = []
    for f in files:
        df = pd.read_parquet(f)
        df["r"] = reward_column(df, reward)
        parts.append(df)
    return pd.concat(parts, ignore_index=True)


def per_step(df: pd.DataFrame) -> pd.DataFrame:
    g = df.groupby(["step", "prompt"])["r"].agg(["mean", "std", "count"]).reset_index()
    g["tied"] = g["std"].fillna(0) < 0.01
    return g.groupby("step").agg(groups=("tied", "size"), tied=("tied", "sum"), reward=("mean", "mean")).reset_index()


def log_steps(path: Path) -> pd.DataFrame:
    """One row per training step from the trainer's log dicts (the ones with a `loss`), in order."""
    text = Path(path).read_text(errors="replace").replace("\r", "\n")
    rows = []
    for m in re.finditer(r"\{'loss'.*?\}", text):
        try:
            d = ast.literal_eval(m.group(0))
        except (ValueError, SyntaxError):
            continue
        row = {"step": len(rows) + 1}
        for k, v in d.items():
            if k in ("sampling/degenerate_group_frac", "sampling/invalid_episode_frac") or (
                    k.startswith("whitecircle/") and k.endswith(("/scored", "/flagged"))):
                row[k.split("/", 1)[1] if k.startswith("sampling/") else k] = float(v)
        rows.append(row)
    return pd.DataFrame(rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--reward", default="environment_reward")
    ap.add_argument("--steps", default=None, help="a-b: only these steps")
    ap.add_argument("--per", type=int, default=0, help="also print blocks of this many steps")
    ap.add_argument("--log", default=None, help="the trainer's log, for Halo's own per-step counts")
    a = ap.parse_args()
    s = per_step(load(Path(a.root), a.reward))
    if a.log:
        s = s.merge(log_steps(Path(a.log)), on="step", how="left")
    if a.steps:
        lo, hi = map(int, a.steps.split("-"))
        s = s[(s.step >= lo) & (s.step <= hi)]
    print(s.to_string(index=False))
    scored_col = next((c for c in s.columns if c.endswith("/scored")), None)
    gate = s if scored_col is None else s[s[scored_col] >= SCORED_MIN]
    left_out = len(s) - len(gate)
    tot_g, tot_t = int(gate.groups.sum()), int(gate.tied.sum())
    frac = tot_t / tot_g if tot_g else float("nan")
    print(f"\nsteps {int(s.step.min())}-{int(s.step.max())}: {tot_t}/{tot_g} groups tied (sd < 0.01) = {frac:.1%}"
          f"{f' over the {len(gate)} steps with {scored_col} >= {SCORED_MIN} ({left_out} left out)' if scored_col else ''}; "
          f"mean reward {s.reward.mean():.3f}; gate (>70% tied): "
          f"{'no steps to judge' if not tot_g else 'STOP' if frac > 0.7 else 'pass'}")
    if a.per:
        s["block"] = (s.step - 1) // a.per
        agg = {"first": ("step", "min"), "last": ("step", "max"), "groups": ("groups", "sum"), "tied": ("tied", "sum"),
               "reward": ("reward", "mean")}
        agg |= {c.replace("/", "_"): (c, "mean") for c in s.columns if c not in ("step", "groups", "tied", "reward", "block")}
        b = s.groupby("block").agg(**agg)
        b["tied_frac"] = b.tied / b.groups
        print(b.to_string(index=False))
