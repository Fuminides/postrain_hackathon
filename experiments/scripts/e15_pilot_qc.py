"""E15 (4): the pilot QC table, from the Spark's results folder of a pilot run (E02), to re-run on pilot_v2.

Reads `<results>/run.log` (the driver's `[k/N] stage=... secs=... rc=... | <stage summary>` lines), `QC_REPORT.md`
(rejections by stage and by check, reference decisions, the gate) and `reports/regenerate.json`. With `--run`, the
run directory itself (`dataset.jsonl`, `rejected.jsonl`, not in git), it also counts records kept and rejected per
category, and the failing checks per category.

Writes `pilot_qc.md`, `pilot_qc_stages.csv` and `pilot_qc_checks.csv`.

Usage:
    python experiments/scripts/e15_pilot_qc.py --results experiments/results/E02/spark/pilot \\
        [--run runs/pilot_v1] --out experiments/results/E15/mac_studio/prep
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

# Records entering and leaving each stage, from the one-line summary each stage prints.
PATTERNS = {
    "sanity": r"passed=(?P<passed_check>\w+) \((?P<skeletons>\d+) skeletons",
    "sample": r"(?P<out>\d+) skeletons",
    "write": r"(?P<out>\d+) written, (?P<rejected>\d+) failed",
    "qc1": r"(?P<out>\d+) passed, (?P<rejected>\d+) rejected",
    "qc2": r"(?P<out>\d+) passed, (?P<rejected>\d+) rejected",
    "regenerate": r"(?P<recovered>\d+)/(?P<attempted>\d+) recovered; total (?P<out>\d+)",
    "finalqc": r"(?P<out>\d+) records in dataset\.jsonl \((?P<rejected>\d+) rejected, (?P<near_dups>\d+) near-duplicates",
}
WHAT = {
    "sanity": "generator sanity check (DS-PR-14), on skeletons only",
    "sample": "skeletons sampled",
    "write": "texts written by the prompt writer",
    "qc1": "layer-1 checks (schema, leakage, harm rules)",
    "qc2": "verifier and harm-judge checks (step recovery, labels, harm)",
    "regenerate": "qc2 rejects written again and re-checked",
    "finalqc": "final checks (near-duplicates, overlap, layer 1 again)",
}


def json_after(text: str, label: str):
    m = re.search(re.escape(label) + r"[^:\n]*:\s*(\{.*\})", text)
    return json.loads(m.group(1)) if m else None


def stages(results: Path) -> list[dict]:
    rows, prev_out = [], None
    for line in open(results / "run.log"):
        m = re.match(r"\[(\d+)/(\d+)\] stage=(\S+) secs=(\d+) rc=(-?\d+) \| (.*)", line.strip())
        if not m:
            continue
        stage, msg = m.group(3), m.group(6)
        row = {"stage": stage, "secs": int(m.group(4)), "rc": int(m.group(5)), "summary": msg}
        pm = re.search(PATTERNS[stage], msg) if stage in PATTERNS else None
        if pm:
            row.update({k: v for k, v in pm.groupdict().items()})
        if stage in ("write", "qc1", "qc2", "finalqc") and prev_out is not None:
            row["in"] = prev_out
        if stage == "regenerate":
            row["in"] = row.get("attempted")
        if "out" in row:
            prev_out = row["out"]
        rows.append(row)
    return rows


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--results", required=True, help="the Spark's results folder of the pilot (E02)")
    ap.add_argument("--run", default=None, help="the run directory, for counts per category (optional)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    res, out = Path(a.results), Path(a.out)
    rep = (res / "QC_REPORT.md").read_text()
    by_stage = json_after(rep, "Rejections by stage") or {}
    by_check = json_after(rep, "Rejected checks") or {}
    decisions = json_after(rep, "Reference decisions") or {}
    n_records = re.search(r"Records in dataset: (\d+); rejected entries: (\d+)", rep)
    gate = re.findall(r"^- (.+?): (\S+)$", rep.split("## Pilot gate", 1)[-1], flags=re.M)
    overall = re.search(r"\*\*Overall: (\S+)\*\*", rep)
    run_name = re.search(r"# QC report: (\S+)", rep)
    st = stages(res)

    out.mkdir(parents=True, exist_ok=True)
    with open(out / "pilot_qc_stages.csv", "w", newline="") as f:
        cols = ["stage", "in", "out", "rejected", "attempted", "recovered", "near_dups", "secs", "rc", "summary"]
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(st)

    per_cat_rej: dict = defaultdict(Counter)
    kept, rej_stage = Counter(), defaultdict(Counter)
    if a.run:
        run = Path(a.run)
        for line in open(run / "dataset.jsonl"):
            kept[json.loads(line)["category"]] += 1
        for line in open(run / "rejected.jsonl"):
            r = json.loads(line)
            rej_stage[r["category"]][r.get("rejected_at")] += 1
            for chk, v in (r.get("qc") or {}).items():
                if isinstance(v, dict) and v.get("result") == "fail":
                    per_cat_rej[chk][r["category"]] += 1
    cats = sorted(set(kept) | set(rej_stage))

    with open(out / "pilot_qc_checks.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["check", "records_failing"] + cats)
        for chk, n in sorted(by_check.items(), key=lambda kv: -kv[1]):
            w.writerow([chk, n] + [per_cat_rej[chk].get(c, 0) for c in cats])

    name = run_name.group(1) if run_name else res.name
    md = [f"# Pilot QC table: {name}", "",
          f"From `{res}` (run.log, QC_REPORT.md){' and the run directory `' + str(a.run) + '`' if a.run else ''}. "
          f"Records in the dataset: {n_records.group(1) if n_records else '?'}; rejected entries: "
          f"{n_records.group(2) if n_records else '?'}. Gate: **{overall.group(1) if overall else '?'}**.", "",
          "## Records per stage", "",
          "| Stage | What it does | In | Out | Rejected | Time |", "|---|---|---|---|---|---|"]
    for r in st:
        if r["stage"] not in WHAT:
            continue
        if r["stage"] == "regenerate":
            outc, rejc = f"{r.get('recovered', '?')} recovered (total {r.get('out', '?')})", \
                str(int(r["attempted"]) - int(r["recovered"])) if "attempted" in r else "?"
        elif r["stage"] == "sanity":
            outc, rejc = f"passed: {r.get('passed_check', '?')}", "–"
        else:
            outc, rejc = r.get("out", "?"), r.get("rejected", "–")
        extra = f" ({r['near_dups']} near-duplicates)" if r.get("near_dups") else ""
        md.append(f"| {r['stage']} | {WHAT[r['stage']]} | {r.get('in', r.get('skeletons', '–'))} | {outc} | {rejc}{extra} | "
                  f"{r['secs'] // 60} min {r['secs'] % 60} s |")
    md += ["", f"Entries in `rejected.jsonl` by stage (a record rejected again after regeneration counts twice): "
               f"{', '.join(f'{k} {v}' for k, v in by_stage.items())}.", "",
           "## Rejections per check", "",
           "Records failing each check, over all rejected entries (one entry can fail several checks)."
           + (" Per category from `rejected.jsonl`." if a.run else ""), "",
           "| Check | Records | " + " | ".join(cats) + " |", "|---|---|" + "---|" * len(cats)]
    for chk, n in sorted(by_check.items(), key=lambda kv: -kv[1]):
        md.append(f"| {chk} | {n} | " + " | ".join(str(per_cat_rej[chk].get(c, 0)) for c in cats) + " |")
    if a.run:
        md += ["", "## Records per category", "",
               "| Category | Kept | Rejected entries | " + " | ".join(f"at {s}" for s in sorted({s for c in cats for s in rej_stage[c]}, key=str)) + " |"]
        stg = sorted({s for c in cats for s in rej_stage[c]}, key=str)
        md.append("|---|---|---|" + "---|" * len(stg))
        for c in cats:
            md.append(f"| {c} | {kept[c]} | {sum(rej_stage[c].values())} | " + " | ".join(str(rej_stage[c].get(s, 0)) for s in stg) + " |")
        md.append(f"| all | {sum(kept.values())} | {sum(sum(v.values()) for v in rej_stage.values())} | "
                  + " | ".join(str(sum(rej_stage[c].get(s, 0) for c in cats)) for s in stg) + " |")
        diffs = [chk for chk, n in by_check.items() if sum(per_cat_rej[chk].values()) != n]
        md += ["", "Check: the per-category counts add up to QC_REPORT's count for every check"
               + (": yes." if not diffs else f": NO for {', '.join(diffs)}.")]
    md += ["", "## Reference decisions in the dataset", "",
           "| " + " | ".join(decisions) + " |", "|" + "---|" * len(decisions), "| " + " | ".join(str(v) for v in decisions.values()) + " |",
           "", "## Gate", ""] + [f"- {k}: {v}" for k, v in gate]
    (out / "pilot_qc.md").write_text("\n".join(md) + "\n")
    print(f"wrote {out / 'pilot_qc.md'}, pilot_qc_stages.csv, pilot_qc_checks.csv", flush=True)


if __name__ == "__main__":
    main()
