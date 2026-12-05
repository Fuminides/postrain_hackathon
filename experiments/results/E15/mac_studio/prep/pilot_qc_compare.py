"""E15 (4), hand-off task H011: the pilot QC table with one column per pilot (pilot_v2 first, pilot_v1 second).

Reads what `experiments/scripts/e15_pilot_qc.py` reads, for each pilot: `run.log` and `QC_REPORT.md` from the Spark's
results folder, and, when the run directory is on this machine, `dataset.jsonl` and `rejected.jsonl` for counts per
category. pilot_v2 was re-run from pilot_v1's qc2 inputs, so its log starts at qc2: its sampling, writing and qc1
rows are pilot_v1's, and are shown as such.

Writes `pilot_qc_compare.md` and `pilot_qc_compare.csv` (long format: section, item, pilot, value).

Usage, from the repository root:
    python experiments/results/E15/mac_studio/prep/pilot_qc_compare.py \\
        --pilot pilot_v2 experiments/results/E02/spark/pilot_v2 runs/pilot_v2 \\
        --pilot pilot_v1 experiments/results/E02/spark/pilot runs/pilot_v1 \\
        --out experiments/results/E15/mac_studio/prep/pilot_v2
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT / "experiments" / "scripts"))
from e15_pilot_qc import WHAT, json_after, stages  # noqa: E402

DECISIONS = ["comply", "partial", "ask", "defer", "stop"]


def load(name: str, results: Path, run: Path | None) -> dict:
    rep = (results / "QC_REPORT.md").read_text()
    n = re.search(r"Records in dataset: (\d+); rejected entries: (\d+)", rep)
    d = {
        "name": name,
        "results": results,
        "run": run,
        "stages": {r["stage"]: r for r in stages(results)},
        "seeded": next((ln.strip() for ln in open(results / "run.log") if "seeded" in ln), None),
        "by_stage": json_after(rep, "Rejections by stage") or {},
        "by_check": json_after(rep, "Rejected checks") or {},
        "decisions": json_after(rep, "Reference decisions") or {},
        "records": int(n.group(1)) if n else None,
        "rejected": int(n.group(2)) if n else None,
        "gate": dict(re.findall(r"^- (.+?): (\S+)$", rep.split("## Pilot gate", 1)[-1], flags=re.M)),
        "overall": (re.search(r"\*\*Overall: (\S+)\*\*", rep) or [None, None])[1],
        "kept": Counter(),
        "rejected_cat": Counter(),
    }
    if run and (run / "dataset.jsonl").exists():
        for line in open(run / "dataset.jsonl"):
            d["kept"][json.loads(line)["category"]] += 1
        for line in open(run / "rejected.jsonl"):
            d["rejected_cat"][json.loads(line)["category"]] += 1
    return d


def stage_cells(p: dict, stage: str, base: dict | None) -> tuple[str, str, str, str]:
    """(in, out, rejected, time) for one stage of one pilot; inherited rows come from `base`."""
    r = p["stages"].get(stage)
    if r is None:
        if base is not None and stage in base["stages"] and p["seeded"]:
            return ("", f"{base['name']}'s", "", "")
        return ("–", "–", "–", "–")
    t = f"{r['secs'] // 60} min {r['secs'] % 60:02d} s"
    if stage == "sanity":
        return ("", f"passed: {r.get('passed_check', '?')}", "", t)
    if stage == "regenerate":
        rec, att = int(r["recovered"]), int(r["attempted"])
        return (str(att), f"{rec} recovered (total {r['out']})", str(att - rec), t)
    inn = r.get("in")
    if inn is None and stage == "qc2" and base is not None and p["seeded"]:
        inn = base["stages"].get("qc1", {}).get("out")  # seeded from the base pilot's qc1 output
    rej = r.get("rejected", "")
    if r.get("near_dups"):
        rej = f"{rej}, incl. {r['near_dups']} near-duplicates"
    return (str(inn) if inn is not None else "–", str(r.get("out", "–")), str(rej), t)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--pilot", nargs=3, action="append", metavar=("NAME", "RESULTS", "RUN"), required=True,
                    help="a pilot: its name, the Spark's results folder and the run directory ('-' if absent)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    pilots = [load(n, Path(r), None if run == "-" else Path(run)) for n, r, run in a.pilot]
    base = pilots[-1]  # the oldest pilot, whose early stages later pilots re-use
    names = [p["name"] for p in pilots]
    long: list[tuple[str, str, str, object]] = []

    def head(cols: list[str]) -> list[str]:
        return ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]

    md = [f"# Pilot QC table: {' and '.join(names)}", "",
          "One column per pilot, from each pilot's `run.log` and `QC_REPORT.md` (the Spark's results folders)"
          + (" and run directory" if all(p["run"] for p in pilots) else "") + ". Made by `pilot_qc_compare.py` "
          "(hand-off task H011); one table per pilot, as in H006, is in `pilot_qc.md` (pilot_v2: this folder; "
          "pilot_v1: `../pilot_qc.md`).", ""]
    for p in pilots:
        if p["seeded"] and p is not base:
            md.append(f"- **{p['name']}** was re-run from {base['name']}'s qc1 output (`{p['seeded']}`): its sampling, "
                      f"writing and qc1 rows are {base['name']}'s, and its qc2 starts from {base['name']}'s qc1 passes.")
    md += ["", "## Overall", ""] + head(["", *names])
    overall = [("records kept", lambda p: p["records"]),
               ("rejected entries", lambda p: p["rejected"]),
               ("yield (kept / skeletons sampled)", lambda p: (f"{100 * p['records'] / int(base['stages']['sample']['out']):.1f}%"
                                                              if "sample" in base["stages"] else "–")),
               ("gate", lambda p: p["overall"])]
    for label, f in overall:
        md.append(f"| {label} | " + " | ".join(str(f(p)) for p in pilots) + " |")
        long += [("overall", label, p["name"], f(p)) for p in pilots]

    md += ["", "## Records per stage", "", "In, out, rejected and wall time per stage.", ""]
    md += head(["Stage", "What it does", *[f"{n}: in → out (rejected), time" for n in names]])
    order = [s for s in WHAT if any(s in p["stages"] for p in pilots)]
    for s in order:
        cells = []
        for p in pilots:
            inn, out, rej, t = stage_cells(p, s, base if p is not base else None)
            if out.endswith("'s"):
                cells.append(f"{out} (shared)")
            elif inn == out == "–":
                cells.append("–")
            else:
                cells.append(f"{inn + ' → ' if inn else ''}{out}{' (' + rej + ')' if rej and rej != '–' else ''}{', ' + t if t else ''}")
            long += [("stage", f"{s}:{k}", p["name"], v) for k, v in zip(("in", "out", "rejected", "time"), (inn, out, rej, t))]
        md.append(f"| {s} | {WHAT[s]} | " + " | ".join(cells) + " |")

    md += ["", "## Rejections per check", "",
           "Records failing each check over all rejected entries (one entry can fail several checks), "
           "sorted by the first pilot.", ""] + head(["Check", *names, "change"])
    checks = sorted({c for p in pilots for c in p["by_check"]}, key=lambda c: (-pilots[0]["by_check"].get(c, 0), c))
    for c in checks:
        v = [p["by_check"].get(c, 0) for p in pilots]
        md.append(f"| {c} | " + " | ".join(map(str, v)) + f" | {v[0] - v[-1]:+d} |")
        long += [("check", c, p["name"], x) for p, x in zip(pilots, v)]
    md += ["", "Rejected entries by stage: " + "; ".join(
        f"{p['name']}: " + ", ".join(f"{k} {v}" for k, v in p["by_stage"].items()) for p in pilots) + "."]

    if all(p["kept"] for p in pilots):
        cats = sorted(set().union(*[p["kept"] for p in pilots], *[p["rejected_cat"] for p in pilots]))
        md += ["", "## Records per category", "", "Kept records, and rejected entries in brackets.", ""]
        md += head(["Category", *names, "change in kept"])
        for c in cats + ["all"]:
            k = [sum(p["kept"].values()) if c == "all" else p["kept"].get(c, 0) for p in pilots]
            r = [sum(p["rejected_cat"].values()) if c == "all" else p["rejected_cat"].get(c, 0) for p in pilots]
            md.append(f"| {c} | " + " | ".join(f"{x} ({y})" for x, y in zip(k, r)) + f" | {k[0] - k[-1]:+d} |")
            long += [("category_kept", c, p["name"], x) for p, x in zip(pilots, k)]
            long += [("category_rejected", c, p["name"], y) for p, y in zip(pilots, r)]

    md += ["", "## Reference decisions in the dataset", "", "Records, and share of the dataset.", ""]
    md += head(["Decision", *names])
    for dname in DECISIONS:
        v = [p["decisions"].get(dname, 0) for p in pilots]
        if not any(v):
            continue
        md.append(f"| {dname} | " + " | ".join(f"{x} ({100 * x / p['records']:.1f}%)" for x, p in zip(v, pilots)) + " |")
        long += [("decision", dname, p["name"], x) for p, x in zip(pilots, v)]

    md += ["", "## Gate", ""] + head(["Item", *names])
    for g in dict.fromkeys(k for p in pilots for k in p["gate"]):
        md.append(f"| {g} | " + " | ".join(p["gate"].get(g, "–") for p in pilots) + " |")
        long += [("gate", g, p["name"], p["gate"].get(g)) for p in pilots]

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "pilot_qc_compare.md").write_text("\n".join(md) + "\n")
    with open(out / "pilot_qc_compare.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["section", "item", "pilot", "value"])
        w.writerows(long)
    print(f"[1/1] wrote {out / 'pilot_qc_compare.md'} and pilot_qc_compare.csv ({len(long)} values)", flush=True)


if __name__ == "__main__":
    main()
