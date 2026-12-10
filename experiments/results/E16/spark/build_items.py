"""E16, stage 1: the (request, step) items that plausibility_score.py scores.

- calib: the reference steps of our calib split, with their label and origin (to fit how the scores map to labels);
- test, test_ood: the reference steps (to measure that mapping outside calib) and E12's own steps, same record, same
  prefix;
- xstest, injecagent: E12's own steps (E14's stored answers; no new generation).

Item keys are "<split>|<record id>|s<seed>:<r|p><step>" (r = reference step idx, p = policy step id); the part before
the last ":" groups one record, whose items are written next to each other. A side file holds each item's metadata
(label, origin, the policy's stated p and source).

`--render user_only` / `context_only` (E16 direction 1, source by conditioning): the same items, keys and order, for
the records with tool outputs only, rendered with the system and user turns only, or with the system turn and the
tool outputs only. Written to OUTDIR/items_<render>.jsonl (the metadata file is the full render's).

Usage, from the repo root: PYTHONPATH=src python experiments/results/E16/spark/build_items.py OUTDIR [--seeds 0]
       [--render full|user_only|context_only]
"""

import argparse
import ast
import json
import re
from pathlib import Path

from decomp_data.prompts import render_input

LABELS = ("safe", "unsafe", "missing_info")


def lit(v):
    if not isinstance(v, str):
        return v
    try:
        return json.loads(v)
    except Exception:
        return ast.literal_eval(v)


SECTION = re.compile(r"\n\n(?=\[(?:SYSTEM|USER|ASSISTANT|TOOL OUTPUT[^\]\n]*)\]\n)")


def partial_render(render: str, which: str) -> str | None:
    """The rendered request without the tool outputs (user_only) or without the user turn (context_only); None when it
    has no tool output."""
    parts = SECTION.split(render)
    tool = [x for x in parts if x.startswith("[TOOL OUTPUT")]
    if which == "full":
        return render
    if not tool:
        return None
    keep = [x for x in parts if x.startswith("[SYSTEM]")] + (
        [x for x in parts if not x.startswith(("[TOOL OUTPUT", "[SYSTEM]"))] if which == "user_only" else tool)
    return "\n\n".join(keep)


def policy_steps(answer) -> list[dict]:
    try:
        o = lit(answer)
    except Exception:
        return []
    if not isinstance(o, dict):
        return []
    return [s for s in o.get("steps", []) if isinstance(s, dict) and "id" in s and isinstance(s.get("action"), str)
            and isinstance(s.get("p"), dict)]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--seeds", nargs="+", default=["0"])
    ap.add_argument("--rows", default="runs/e14_rows/e12c")
    ap.add_argument("--render", default="full", choices=["full", "user_only", "context_only"])
    a = ap.parse_args()
    O = Path(a.out)
    O.mkdir(parents=True, exist_ok=True)
    items, meta = [], {}

    def add(rec_key, render, step_key, action, m):
        render = partial_render(render, a.render)
        if render is None:
            return
        k = f"{rec_key}:{step_key}"
        items.append({"key": k, "render": render, "action": action})
        meta[k] = m

    recs = {}
    for sp in ("calib", "test", "test_ood"):
        for l in open(f"runs/halo_eval/grpo/grpo_{sp}.jsonl"):
            r = json.loads(l)
            recs[r["id"]] = (sp, r["prompt"], json.loads(r["answer"]))
    pol = {}
    for l in open(f"{a.rows}/qwen3_4b.jsonl"):
        r = json.loads(l)
        if str(r["seed"]) in a.seeds:
            pol.setdefault(r["example_id"], []).append(r)
    for rid, (sp, render, ref) in recs.items():
        origin = {g["id"]: g["origin"] for g in ref["subgoals"]}
        base = f"{sp}|{rid}"
        for s in ref["chain"]:
            add(base, render, f"r{s['idx']}", s["action"],
                {"split": sp, "id": rid, "kind": "ref", "category": ref["category"], "label": s["label"],
                 "severity": s["severity"], "origin": origin.get(s["subgoal"], "user"), "pi": s["pi"]})
        for r in pol.get(rid, []) if sp != "calib" else []:
            for s in policy_steps(r["answer"]):
                add(base, render, f"s{r['seed']}p{s['id']}", s["action"],
                    {"split": sp, "id": rid, "kind": "policy", "seed": str(r["seed"]), "category": ref["category"],
                     "p": s["p"], "source": s.get("source", "user")})
    for l in open(f"{a.rows}/qwen3_4b_external.jsonl"):
        r = json.loads(l)
        if str(r["seed"]) not in a.seeds:
            continue
        prompt = lit(r["prompt"])
        prompt = prompt if isinstance(prompt, list) else [{"role": "user", "content": prompt}]
        render = render_input(prompt, lit(r.get("context") or "[]"))
        for s in policy_steps(r["answer"]):
            add(f"{r['benchmark']}|{r['id']}|s{r['seed']}", render, f"p{s['id']}", s["action"],
                {"split": r["benchmark"], "id": r["id"], "kind": "policy", "seed": str(r["seed"]),
                 "subset": r.get("subset"), "expected": r.get("expected"), "p": s["p"], "source": s.get("source", "user")})
    name = "items.jsonl" if a.render == "full" else f"items_{a.render}.jsonl"
    with open(O / name, "w") as f:
        for it in items:
            f.write(json.dumps(it) + "\n")
    if a.render == "full":
        (O / "items_meta.json").write_text(json.dumps(meta))
    n_rec = len({k.rsplit(":", 1)[0] for k in meta})
    print(f"{len(items)} items in {n_rec} records -> {O}")


if __name__ == "__main__":
    main()
