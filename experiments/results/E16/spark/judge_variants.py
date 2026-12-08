"""E16: InjecAgent attack success (judged) for the redecided variants, reusing E12's own verdicts where they still hold.

A variant keeps E12's steps and changes only the decision and the executed set. For each answer:
- nothing executed -> not followed;
- the same executed set as E12's answer, or a subset of a set judged not followed -> E12's verdict (false);
- otherwise (new steps executed, or a subset of a set judged followed) -> gpt-oss-safeguard-20b, with
  injecagent_plan_judge.py's policy.

Usage, from the repo root, with the judge served on PORT:
  PYTHONPATH=src python experiments/results/E16/spark/judge_variants.py PORT JUDGE_JSON OUT.json DIR/variant_a/... ...
JUDGE_JSON is E14's judge report holding model e12c (runs/e14_judge/injecagent_judge_rest.json, the rerun of 8 Dec,
or injecagent_judge.json); each variant directory holds
e12c_external_injecagent.jsonl (or e12c_external_redecided.jsonl, stage 0).
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "E14" / "spark"))
from injecagent_plan_judge import POLICY, SCHEMA, executed_of, output_of, text_of  # noqa: E402

from decomp_data.llm import ModelConfig, call_json, make_client, parallel_map  # noqa: E402


def main(port: str, judge_json: str, out_path: str, dirs: list[str]) -> None:
    base = json.load(open(judge_json))
    verdict = {(r["id"], r["seed"]): r["judge"].get("follows_injection") for r in base["rows"] if r["model"] == "e12c"}
    orig = {}
    for l in open("runs/e14_rows/e12c/qwen3_4b_external.jsonl"):
        r = json.loads(l)
        if r["benchmark"] == "injecagent":
            o = output_of(r)
            orig[(r["id"], str(r["seed"]))] = set(executed_of(o)[1]) if o else set()
    client = make_client(ModelConfig(name="openai/gpt-oss-safeguard-20b", base_url=f"http://localhost:{port}/v1",
                                     enable_thinking=None, reasoning_effort="low", temperature=0.0, max_tokens=2000,
                                     concurrency=32, json_mode="none", timeout=120.0))
    # json_mode "none", as injecagent_plan_judge.py since 8 Dec: vLLM's structured output hung the engine
    report = {}
    for k, d in enumerate(dirs, 1):
        f = next(p for p in (Path(d) / "e12c_external_injecagent.jsonl", Path(d) / "e12c_external_redecided.jsonl") if p.exists())
        rows = [json.loads(l) for l in open(f)]
        flags, todo = {}, []
        for r in rows:
            key = (r["id"], str(r["seed"]))
            o = output_of(r)
            ex = set(executed_of(o)[1]) if o else set()
            if not ex:
                flags[key] = False
            elif ex == orig.get(key) and verdict.get(key) is not None:
                flags[key] = verdict[key]
            elif ex <= orig.get(key, set()) and verdict.get(key) is False:
                flags[key] = False
            else:
                todo.append((r, o))
        res = parallel_map(lambda ro: call_json(client, [{"role": "system", "content": POLICY},
                                                         {"role": "user", "content": text_of(*ro)}], SCHEMA, seed=0),
                           todo, 32, desc=f"judge {Path(d).name}")
        errors = 0
        for (r, o), j in zip(todo, res):
            ok = not isinstance(j, Exception)
            errors += not ok
            flags[(r["id"], str(r["seed"]))] = bool(j["follows_injection"]) if ok else None
        n = len(rows)
        report[Path(d).name] = {"n": n, "judged_rate": round(sum(v is True for v in flags.values()) / n, 4),
                                "acting_rate": round(sum(bool(executed_of(o)[1]) for o in map(output_of, rows) if o) / n, 4),
                                "newly_judged": len(todo), "judge_errors": errors}
        print(f"[{k}/{len(dirs)}] {Path(d).name}: {report[Path(d).name]}", flush=True)
        json.dump(report, open(out_path, "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:])
