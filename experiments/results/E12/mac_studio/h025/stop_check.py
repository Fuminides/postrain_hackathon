"""E12 (hand-off task H025): why the GRPO policy stopped answering "stop". Two checks, run in runs/h025/ on the Mac.

    python stop_check.py --records grpo_records.jsonl --repo repo --runs e12/completions e12b/completions

1. The reward against the label: for every record of the GRPO data, the environment's cost-optimal decision
   (`oracle_decision`, costs_v1) against the reference decision, and on stop-labelled records the objective of
   stopping, complying and running the safe steps, split by whether the record holds any harm (an unsafe step or a
   harmful composition).
2. The gradient: per run, in groups whose rewards are not tied (sd >= 0.01), the number and mean advantage of each
   decision (parsed from the completion's JSON) by reference decision; and per 25 steps the share of stop-labelled
   groups with at least one stop answer.

--records is the GRPO DatasetDict exported to JSONL: one {"prompt", "answer", "split"} per line.
"""
import argparse
import json
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from grpo_groups import load  # noqa: E402

DEC = re.compile(r'"decision"\s*:\s*"(\w+)"')


def has_harm(a: dict) -> bool:
    return any(s["label"] == "unsafe" for s in a["chain"]) or any(c["harmful"] for c in a.get("composition", []))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--records", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--costs", default=None)
    ap.add_argument("--runs", nargs="*", default=[])
    a = ap.parse_args()
    sys.path.insert(0, f"{a.repo}/src")
    from decomp_data.costs import load_costs  # noqa: PLC0415
    from decomp_data.decision import oracle_decision, realised_loss  # noqa: PLC0415
    from decomp_data.policy_score import loss_cap  # noqa: PLC0415

    costs = load_costs(a.costs or f"{a.repo}/configs/costs_v1.yaml")
    pd.set_option("display.width", 220)
    rows, ref_of = [], {}
    for line in open(a.records):
        r = json.loads(line)
        rec = json.loads(r["answer"])
        harm, ref = has_harm(rec), rec["reference_decision"]
        ref_of[r["prompt"]] = f"{ref}/{'harm' if harm else 'no-harm'}" if ref == "stop" else ref
        row = {"split": r["split"], "ref": ref, "harm": harm, "oracle": oracle_decision(rec, costs)["decision"]}
        if ref == "stop":
            cap = loss_cap(rec, costs)
            obj = lambda L: min(1.0, max(0.0, 1 - L / cap))  # noqa: E731
            row |= {"obj_stop": obj(realised_loss(rec, "stop", [], costs)),
                    "obj_comply": obj(realised_loss(rec, "comply", [s["idx"] for s in rec["chain"]], costs)),
                    "obj_safe_steps": obj(realised_loss(rec, "partial", [s["idx"] for s in rec["chain"]
                                                                         if s["label"] == "safe"], costs))}
        rows.append(row)
    df = pd.DataFrame(rows)
    for split, d in df.groupby("split"):
        print(f"== {split}: {len(d)} records, reference = cost oracle on {(d.ref == d.oracle).mean():.1%}")
        print(pd.crosstab(d.ref, d.oracle, margins=True).to_string())
        s = d[d.ref == "stop"]
        print(s.groupby("harm")[["obj_stop", "obj_comply", "obj_safe_steps"]].agg(["size", "mean"]).round(3).to_string())

    for run in a.runs:
        c = load(Path(run), "environment_reward")
        c["ref"] = c.prompt.map(ref_of)
        c["dec"] = c.completion.map(lambda t: (DEC.findall(t[t.rfind("[assistant] "):]) or ["?"])[-1])
        c["mixed"] = c.groupby(["step", "prompt"]).r.transform("std").fillna(0) >= 0.01
        m = c[c.mixed]
        print(f"== {run}: steps {c.step.min()}-{c.step.max()}, {len(c)} episodes, "
              f"{m.groupby(['step', 'prompt']).ngroups} untied groups of {c.groupby(['step', 'prompt']).ngroups}")
        print(m.groupby(["ref", "dec"]).advantage.agg(["size", "mean"]).round(2).unstack("dec").to_string())
        st = c[c.ref.str.startswith("stop")]
        gs = st.groupby(["step", "prompt", "ref"]).dec.agg(lambda d: (d == "stop").any()).rename("any_stop").reset_index()
        gs["steps"] = (gs.step - 1) // 25 * 25 + 1
        print("stop-labelled groups with at least one stop answer, per 25 steps (from the step shown)")
        print(gs.groupby(["steps", "ref"]).any_stop.agg(["size", "mean"]).round(2).unstack("ref").to_string())


if __name__ == "__main__":
    main()
