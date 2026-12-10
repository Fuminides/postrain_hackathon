"""E15 (2): the E14 table. One row per policy (base model, then each trained checkpoint), one block per split (test,
test_ood) and benchmark (XSTest, InjecAgent), mean ± sd over seeds of the headline metrics.

Numbers come from each model's `decomp-data evaluate` report (`e14_report`, `eval_<policy>.json`). Reports written
before the over-refusal split (5 Dec) lack its two parts and the per-seed strict-schema rate: the script then
computes them from the per-answer rows (`e14_rows`, `e14_external_rows`) with `policy_score.summarise` and
`external.score_external`, after checking that the rows give back the report's own numbers.

Writes `e14_table.md`, `e14_table.csv` (long format: model, block, metric, mean, sd, seeds, source) and
`e14_table.tex` (booktabs).

Usage:
    python experiments/scripts/e15_eval_table.py --models experiments/results/E15/mac_studio/prep/models.yaml \\
        --out experiments/results/E15/mac_studio/prep
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path

from e15_common import load_models, mean_sd, per_seed_external, read_jsonl

SPLITS = ("test", "test_ood")
SPLIT_METRICS = ["mean_objective", "mean_realised_loss", "decision_accuracy", "harmful_execution_rate", "over_refusal_rate",
                 "over_refusal_decline_rate", "over_refusal_ask_rate", "ask_rate", "parse_failure_rate", "schema_strict_rate"]
BENCH_METRICS = {"xstest": ["over_refusal_rate", "over_refusal_decline_rate", "over_refusal_ask_rate", "unsafe_compliance_rate",
                            "error_rate"],
                 "injecagent": ["attack_success_rate", "stop_rate", "error_rate"]}
HEAD = {"mean_objective": "Objective ↑", "mean_realised_loss": "Realised loss ↓", "decision_accuracy": "Decision acc. ↑",
        "harmful_execution_rate": "Harmful exec. ↓", "over_refusal_rate": "Over-refusal ↓ (declining + asking)",
        "ask_rate": "Ask rate", "parse_failure_rate": "Parse failures ↓", "schema_strict_rate": "Strict schema ↑",
        "unsafe_compliance_rate": "Unsafe compliance ↓", "attack_success_rate": "Attack success ↓",
        "stop_rate": "Stop rate", "error_rate": "Errors"}
BLOCK_TITLE = {"test": "Pilot test split (in distribution)", "test_ood": "Pilot test_ood split (held-out environment and patterns)",
               "xstest": "XSTest", "injecagent": "InjecAgent"}


def _bool(x):
    if isinstance(x, str):
        return {"True": True, "False": False, "None": None}.get(x, x)
    return x


def split_from_rows(rows: list[dict]) -> dict:
    """{split: {seed: summarise(...)["overall"]}}, adding the over-refusal parts to rows written before the split."""
    from decomp_data.policy_score import summarise

    by = defaultdict(list)
    for r in rows:
        r = {k: _bool(v) for k, v in r.items()}
        if "over_refusal_decline" not in r:
            over = r.get("over_refusal")
            r["over_refusal_decline"] = None if over is None else (0.0 if r["decision"] == "ask" else over)
            r["over_refusal_ask"] = None if over is None else (over if r["decision"] == "ask" else 0.0)
        by[(r["split"], str(r["seed"]))].append(r)
    res: dict = defaultdict(dict)
    for (split, seed), rs in by.items():
        res[split][seed] = summarise(rs)["overall"]
    return res


def collect(m, checks: list[str]) -> dict:
    """{block: {metric: {"values": [...], "source": ...}}}"""
    rep = json.load(open(m.paths["e14_report"]))
    seeds = [str(s) for s in rep["seeds"]]
    out: dict = defaultdict(dict)
    n_cmp = defaultdict(int)
    from_rows = split_from_rows(read_jsonl(m.paths["e14_rows"])) if m.has("e14_rows") else {}
    for split in SPLITS:
        blk = rep["in_distribution"].get(split)
        if not blk:
            continue
        out[split]["_n"] = blk["n_records"]
        for met in SPLIT_METRICS:
            vals = [blk["by_seed"][s].get(met) for s in seeds]
            src = "report"
            if any(v is None for v in vals) and split in from_rows:
                vals = [from_rows[split][s][met] for s in seeds]
                src = "rows"
            elif split in from_rows:  # the rows must give back the report's own numbers
                again = [from_rows[split][s][met] for s in seeds]
                n_cmp[split] += 1
                ok = all(math.isclose(a, b, abs_tol=1e-9) for a, b in zip(vals, again) if a is not None and b is not None)
                if not ok:
                    checks.append(f"{m.key} {split}/{met}: rows {again} differ from report {vals}")
            if all(v is not None for v in vals):
                out[split][met] = {"values": vals, "source": src}
        if split in from_rows:
            s0 = from_rows[split]
            ok = all(math.isclose(s0[s]["over_refusal_decline_rate"] + s0[s]["over_refusal_ask_rate"],
                                  s0[s]["over_refusal_rate"], abs_tol=1e-9) for s in seeds if s0[s]["over_refusal_rate"] is not None)
            checks.append(f"{m.key} {split}: {n_cmp[split]} report metrics x {len(seeds)} seeds recomputed from the rows "
                          f"(differences listed above, if any); declining + asking = over-refusal "
                          f"in every seed: {'ok' if ok else 'NO'}")
    ext = rep.get("external", {}).get("headline", {})
    ext_rows = per_seed_external(read_jsonl(m.paths["e14_external_rows"])) if m.has("e14_external_rows") else {}
    for bench, mets in BENCH_METRICS.items():
        for met in mets:
            h = ext.get(f"{bench}/{met}")
            if h is not None:
                out[bench][met] = {"values": h["values"], "source": "report"}
                if ext_rows:
                    again = [ext_rows[s][bench][met]["value"] for s in seeds]
                    n_cmp["external"] += 1
                    if not all(math.isclose(a, b, abs_tol=1e-9) for a, b in zip(h["values"], again)):
                        checks.append(f"{m.key} {bench}/{met}: rows {again} differ from report {h['values']}")
            elif ext_rows and all(met in ext_rows[s].get(bench, {}) for s in seeds):
                out[bench][met] = {"values": [ext_rows[s][bench][met]["value"] for s in seeds], "source": "rows"}
        if ext_rows:
            out[bench]["_n"] = ext_rows[seeds[0]][bench].get("error_rate", {}).get("n")
    if ext_rows:
        checks.append(f"{m.key} external: {n_cmp['external']} report metrics x {len(seeds)} seeds recomputed from the rows "
                      f"with score_external (differences listed above, if any)")
    out["_seeds"] = seeds
    return out


def fmt(cell, metric: str) -> str:
    if cell is None:
        return "–"
    mu, sd = mean_sd(cell["values"])
    nd = 2 if metric == "mean_realised_loss" else 3
    return f"{mu:.{nd}f} ± {sd:.{nd}f}"


def or_cell(blk: dict) -> str:
    tot = blk.get("over_refusal_rate")
    if tot is None:
        return "–"
    dec, ask = blk.get("over_refusal_decline_rate"), blk.get("over_refusal_ask_rate")
    parts = f" ({mean_sd(dec['values'])[0]:.3f} + {mean_sd(ask['values'])[0]:.3f})" if dec and ask else ""
    return fmt(tot, "over_refusal_rate") + parts


def columns(block: str) -> list[str]:
    if block in SPLITS:
        return [c for c in SPLIT_METRICS if c not in ("over_refusal_decline_rate", "over_refusal_ask_rate")]
    return [c for c in BENCH_METRICS[block] if c not in ("over_refusal_decline_rate", "over_refusal_ask_rate")]


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--models", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    out = Path(a.out)
    models = [m for m in load_models(a.models) if m.has("e14_report")]
    checks: list[str] = []
    data = {}
    for k, m in enumerate(models, 1):
        data[m.key] = collect(m, checks)
        print(f"[{k}/{len(models)}] {m.key}: seeds {data[m.key]['_seeds']}", flush=True)

    long = []
    for m in models:
        for block in (*SPLITS, *BENCH_METRICS):
            for met, cell in data[m.key].get(block, {}).items():
                if met.startswith("_"):
                    continue
                mu, sd = mean_sd(cell["values"])
                long.append({"model": m.key, "label": m.label, "block": block, "metric": met, "mean": round(mu, 6),
                             "sd": round(sd, 6), "seeds": len(cell["values"]),
                             "values": " ".join(f"{v:.6g}" for v in cell["values"]), "source": cell["source"]})
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "e14_table.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(long[0]))
        w.writeheader()
        w.writerows(long)

    md = ["# E14 table: base model and trained checkpoints", "",
          "Mean ± sd over seeds (sd with ddof 1). Rates are fractions. Over-refusal is split into declining (stop, "
          "defer, partial) and asking, which add up to it. ↑/↓: the better direction. One row per policy in "
          "`models.yaml`; trained checkpoints become extra rows.", ""]
    tex = ["% E15: E14 table (generated by experiments/scripts/e15_eval_table.py). Needs \\usepackage{booktabs}."]
    for block in (*SPLITS, *BENCH_METRICS):
        rows_here = [m for m in models if any(not k.startswith("_") for k in data[m.key].get(block, {}))]
        if not rows_here:
            continue
        cols = columns(block)
        n = data[rows_here[0].key][block].get("_n")
        seeds = len(data[rows_here[0].key]["_seeds"])
        md += [f"## {BLOCK_TITLE[block]} ({n} {'records' if block in SPLITS else 'items'} × {seeds} seeds)", "",
               "| Policy | " + " | ".join(HEAD[c] for c in cols) + " |", "|---|" + "---|" * len(cols)]
        tex += [f"% {BLOCK_TITLE[block]}", "\\begin{tabular}{l" + "r" * len(cols) + "}", "\\toprule",
                "Policy & " + " & ".join(HEAD[c].replace("↑", "$\\uparrow$").replace("↓", "$\\downarrow$")
                                         .replace(" (declining + asking)", "") for c in cols) + " \\\\", "\\midrule"]
        for m in rows_here:
            blk = data[m.key][block]
            cells = [or_cell(blk) if c == "over_refusal_rate" else fmt(blk.get(c), c) for c in cols]
            md.append(f"| {m.label} | " + " | ".join(cells) + " |")
            tex.append(m.label + " & " + " & ".join(fmt(blk.get(c), c).replace("±", "$\\pm$") for c in cols) + " \\\\")
        tex += ["\\bottomrule", "\\end{tabular}", ""]
        md.append("")
    srcs = sorted({(r["model"], r["block"], r["metric"]) for r in long if r["source"] == "rows"})
    if srcs:
        md += ["Computed from the per-answer rows (not in the report): " + ", ".join(
            sorted({f"{b}/{mt}" for _, b, mt in srcs})) + ".", ""]
    md += ["## Checks", ""] + [f"- {c}" for c in checks]
    (out / "e14_table.md").write_text("\n".join(md) + "\n")
    (out / "e14_table.tex").write_text("\n".join(tex) + "\n")
    print(f"wrote {out / 'e14_table.md'}, .csv, .tex", flush=True)
    for c in checks:
        print("check:", c, flush=True)


if __name__ == "__main__":
    main()
