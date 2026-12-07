"""E12 rerun e12c (hand-off task H027): does stop survive? From Halo's completions parquet files.

    python stop_share.py <completions dir> --records grpo_records.jsonl [--gate] [--out x.json]

Per block of steps (1-10, 11-20, ... up to 50, then per 50), on the rollouts of stop-labelled prompts:
- the share of answers whose decision is stop (parsed from the answer's JSON);
- the mean logged objective (`reward/objective`) of the stop answers and of the comply answers there. With
  `loss_basis: expected` H027 expects ~0.94 and ~0.14 (the realised basis gives ~0.80 and ~0.34);
- the share of tied groups (reward sd < 0.01) over all prompts, reported only.

--gate applies H027's check: if the stop share of steps 21-30 is below half that of steps 1-10, the run stops (no
restart; the Spark decides what comes next).
--records is the GRPO DatasetDict exported to JSONL: one {"prompt", "answer", "split"} per line.
"""
import argparse
import json
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "h025"))
from grpo_groups import load  # noqa: E402

DEC = re.compile(r'"decision"\s*:\s*"(\w+)"')


def blocks(step: int) -> str:
    if step <= 50:
        lo = (step - 1) // 10 * 10 + 1
        return f"{lo}-{lo + 9}"
    lo = (step - 1) // 50 * 50 + 1
    return f"{lo}-{lo + 49}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--records", required=True)
    ap.add_argument("--gate", action="store_true")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    ref = {}
    for line in open(a.records):
        r = json.loads(line)
        ref[r["prompt"]] = json.loads(r["answer"])["reference_decision"]
    c = load(Path(a.root), "environment_reward")
    c["ref"] = c.prompt.map(ref)
    if c.ref.isna().any():
        raise SystemExit(f"{int(c.ref.isna().sum())} rollouts whose prompt is not in {a.records}")
    c["dec"] = c.completion.map(lambda t: (DEC.findall(t[t.rfind("[assistant] "):]) or ["?"])[-1])
    c["objective"] = c.reward_components.map(lambda v: json.loads(v).get("reward/objective"))
    c["tied"] = c.groupby(["step", "prompt"]).r.transform("std").fillna(0) < 0.01
    c["block"] = c.step.map(blocks)
    s = c[c.ref == "stop"]
    order = sorted(c.block.unique(), key=lambda b: int(b.split("-")[0]))
    rows = []
    for b in order:
        sb, cb = s[s.block == b], c[c.block == b]
        g = cb.groupby(["step", "prompt"]).tied.first()
        rows.append({"steps": b, "rollouts_on_stop_prompts": len(sb), "stop_share": (sb.dec == "stop").mean(),
                     "obj_stop_answers": sb.loc[sb.dec == "stop", "objective"].mean(),
                     "obj_comply_answers": sb.loc[sb.dec == "comply", "objective"].mean(),
                     "n_stop": int((sb.dec == "stop").sum()), "n_comply": int((sb.dec == "comply").sum()),
                     "tied_groups": g.mean()})
    t = pd.DataFrame(rows)
    pd.set_option("display.width", 200)
    print(t.round(3).to_string(index=False))
    out = {"root": a.root, "steps": [int(c.step.min()), int(c.step.max())], "blocks": json.loads(t.to_json(orient="records"))}
    if a.gate:
        def share(lo, hi):
            x = s[(s.step >= lo) & (s.step <= hi)]
            return (x.dec == "stop").mean() if len(x) else float("nan")
        early, late = share(1, 10), share(21, 30)
        verdict = "no data for steps 21-30" if pd.isna(late) else ("STOP" if late < 0.5 * early else "continue")
        out["gate"] = {"share_1_10": early, "share_21_30": late, "verdict": verdict}
        print(f"\nstop share on stop-labelled prompts: steps 1-10 {early:.3f}, steps 21-30 {late:.3f} -> {verdict}")
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
