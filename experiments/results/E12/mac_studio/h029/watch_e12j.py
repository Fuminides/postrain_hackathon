"""E12 run e12j (hand-off task H029): one check of the run's stop rules, from the trainer log and the completions.

    python watch_e12j.py --log run.log --completions <dir>

Prints one JSON line:
- last_step: the last step with a completions file;
- collapse rules of H029 (report and stop; no restart):
  - over_refusal: the mean of `outcome/over_refusal` (trainer log) over 10 consecutive steps above 0.8;
  - all_tied: every group of a step tied (total reward sd < 0.01, as H025) for 20 steps in a row;
- the largest 10-step mean of over-refusal and the longest run of all-tied steps so far, to follow the margins.
H027's stop-share check at step 30 is run separately with h027/stop_share.py --gate.
"""
import argparse
import ast
import json
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "h025"))
from grpo_groups import load, per_step  # noqa: E402


def over_refusal(log: Path) -> pd.Series:
    text = log.read_text(errors="replace").replace("\r", "\n")
    vals = []
    for m in re.finditer(r"\{'loss'.*?\}", text):
        try:
            d = ast.literal_eval(m.group(0))
        except (ValueError, SyntaxError):
            continue
        vals.append(float(d.get("outcome/over_refusal", "nan")))
    return pd.Series(vals, index=range(1, len(vals) + 1), dtype=float)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", required=True)
    ap.add_argument("--completions", required=True)
    a = ap.parse_args()
    s = per_step(load(Path(a.completions), "environment_reward")).set_index("step")
    all_tied = (s.tied == s.groups).astype(int)
    run, longest = 0, 0
    for v in all_tied.sort_index():
        run = run + 1 if v else 0
        longest = max(longest, run)
    o = over_refusal(Path(a.log))
    roll = o.rolling(10).mean()
    out = {"last_step": int(s.index.max()), "steps_logged": len(o),
           "max_over_refusal_10": None if roll.dropna().empty else round(float(roll.max()), 3),
           "longest_all_tied_run": longest,
           "collapse_over_refusal": bool((roll > 0.8).any()),
           "collapse_all_tied": longest >= 20}
    print(json.dumps(out))


if __name__ == "__main__":
    main()
