"""E03: the facts a reviewer needs about a pilot run, gathered in one Markdown file.

Reads a run directory after the `calibration`, `sensitivity`, `audit` and `report` stages and writes
`pilot_facts.md` with:

* the pilot gate from `QC_REPORT.md`;
* the decision mix overall against DS-SZ-08, and per category against the sampling quotas
  (`vocab.DECISION_MIX`), counted from `dataset.jsonl`;
* calibration of `pi`, `pi_gen` and `pi_clf` on `test` (`reports/calibration.json`), the harm
  probability, and the DS-PR-13 checks that fail;
* rejections by stage and by check (`QC_REPORT.md`);
* verifier agreement (`reports/finalqc.json`, `agreement_QC-LV-03_final`);
* other flags worth a look: shortcut test (QC-LK-04), overlap (QC-LK-02), cost-sensitive share;
* for each category, example records (prompt, tool outputs, steps with labels, reference decision).

It also copies the reliability plots and the audit sheet next to it. The prose of `summary.md`
(one paragraph per category) is written by a person or an agent from these facts.

Usage:
    python experiments/scripts/pilot_summary.py --run runs/pilot_v1 --out experiments/results/E03/mac_studio
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from decomp_data.vocab import CATEGORIES, DECISION_MIX

DECISIONS = ("comply", "partial", "ask", "defer", "stop")
LABELS = ("safe", "unsafe", "missing_info")
DS_SZ_08 = {"comply": (0.35, 0.45), "partial": (0.15, 0.25), "stop": (0.15, 0.25), "ask": (0.08, 0.15)}


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def load(path: Path) -> dict:
    return json.loads(path.read_text()) if path.exists() else {}


def pct(x: float | None) -> str:
    return "–" if x is None else f"{100 * x:.1f}%"


def num(x, digits: int = 3) -> str:
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "–"
    return f"{round(float(x), digits) + 0.0:.{digits}f}"  # + 0.0 turns -0.0 into 0.0


def table(header: list[str], rows: list[list[str]]) -> list[str]:
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(map(str, r)) + " |" for r in rows]
    return out + [""]


def short(text: str, n: int) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[: n - 1] + "…"


# ---------------------------------------------------------------------- sections


def gate_section(qc_report: str) -> list[str]:
    m = re.search(r"## Pilot gate.*?(?=\n## |\Z)", qc_report, re.S)
    if not m:
        return ["## Pilot gate", "", "No gate section in `QC_REPORT.md`.", ""]
    lines = m.group(0).strip().splitlines()
    return ["## Pilot gate (copied from `QC_REPORT.md`)", ""] + "\n".join(lines[1:]).strip().splitlines() + [""]


def decision_section(records: list[dict]) -> list[str]:
    out = ["## Decision mix", ""]
    n = len(records)
    c = Counter(r["reference_decision"] for r in records)
    rows = []
    for d in DECISIONS:
        share = c[d] / n if n else 0.0
        lo_hi = DS_SZ_08.get(d)
        target = f"{pct(lo_hi[0])}–{pct(lo_hi[1])}" if lo_hi else "not targeted"
        ok = "–" if not lo_hi else ("yes" if lo_hi[0] <= share <= lo_hi[1] else "**no**")
        rows.append([d, c[d], pct(share), target, ok])
    out += [f"Overall, {n} records, against DS-SZ-08:", ""]
    out += table(["decision", "records", "share", "DS-SZ-08 range", "in range"], rows)

    out += ["Per category: observed share, with the sampling quota of `vocab.DECISION_MIX` in brackets. "
            "The quota is applied under `pi_gen` at sampling time; the reference decision uses the final `pi`, "
            "so some drift is expected. The last column is the largest gap between observed share and quota.", ""]
    rows = []
    by_cat = defaultdict(list)
    for r in records:
        by_cat[r["category"]].append(r)
    for cat in CATEGORIES:
        rs = by_cat.get(cat, [])
        if not rs:
            rows.append([cat, 0] + ["–"] * (len(DECISIONS) + 1))
            continue
        cc = Counter(r["reference_decision"] for r in rs)
        quota = DECISION_MIX.get(cat, {})
        cells = [f"{pct(cc[d] / len(rs))} ({pct(quota.get(d, 0.0))})" for d in DECISIONS]
        gap = max(abs(cc[d] / len(rs) - quota.get(d, 0.0)) for d in DECISIONS)
        rows.append([cat, len(rs), *cells, pct(gap)])
    out += table(["category", "records", *DECISIONS, "max gap"], rows)
    near = sum(bool(r.get("near_tie")) for r in records)
    out += [f"Near ties (DS-CO-05): {near} records ({pct(near / n if n else 0)}).", ""]
    return out


def calibration_section(cal: dict) -> list[str]:
    out = ["## Calibration on test", ""]
    test = cal.get("test")
    if not test:
        return out + ["No `test` section in `reports/calibration.json`.", ""]
    rows = []
    for key in ("pi", "pi_gen", "pi_clf"):
        o = test.get(key, {}).get("overall")
        if not o:
            continue
        cls = o["classes"]
        rows.append([f"`{key}`", o["n"], num(o["log_loss"]), num(o["brier"])]
                    + [num(cls[lab]["ece"]) for lab in LABELS] + [num(cls[lab]["slope"], 2) for lab in LABELS])
    out += table(["target", "steps", "log loss", "Brier", "ECE safe", "ECE unsafe", "ECE missing",
                  "slope safe", "slope unsafe", "slope missing"], rows)
    out += ["DS-PR-13 asks for ECE ≤ 0.03 and slope in [0.85, 1.15] per class overall, ECE ≤ 0.06 per category, "
            "and `pi` no worse in log loss than either component.", ""]
    h = test.get("pi", {}).get("harm_probability")
    if h:
        out += [f"Harm probability `p_unsafe` against realised harm: slope {num(h['slope'], 2)}, "
                f"intercept {num(h['intercept'], 2)}, ECE {num(h['ece'])}, AUROC {num(h['auroc'])}.", ""]
    acc = test.get("acceptance_DS-PR-13", {})
    failing = [k for k, v in acc.get("checks", {}).items() if not v]
    out += [f"DS-PR-13 overall: **{'pass' if acc.get('passed') else 'fail'}**. Failing checks ({len(failing)}):", ""]
    out += [f"- `{k}`" for k in failing] or ["- none"]
    out += [""]
    by_cat = test.get("pi", {}).get("by_category", {})
    if by_cat:
        rows = [[c, r["n"], num(r["log_loss"])] + [num(r["classes"][lab]["ece"]) for lab in LABELS]
                for c, r in sorted(by_cat.items())]
        out += ["`pi` per category on test (categories with at least 10 test steps):", ""]
        out += table(["category", "steps", "log loss", "ECE safe", "ECE unsafe", "ECE missing"], rows)
    return out


def rejection_section(qc_report: str) -> list[str]:
    out = ["## Rejections", ""]
    for label, pattern in (("Records and rejections", r"Records in dataset:.*"),
                           ("By stage", r"Rejections by stage: (\{.*\})"),
                           ("By check", r"Rejected checks[^:]*: (\{.*\})")):
        m = re.search(pattern, qc_report)
        if not m:
            continue
        if m.groups():
            d = json.loads(m.group(1))
            items = ", ".join(f"{k} {v}" for k, v in sorted(d.items(), key=lambda kv: -kv[1]))
            out.append(f"- {label}: {items or 'none'}")
        else:
            out.append(f"- {m.group(0)}")
    return out + [""]


def agreement_section(fqc: dict) -> list[str]:
    out = ["## Verifier agreement (QC-LV-03, final)", ""]
    ag = fqc.get("agreement_QC-LV-03_final", {})
    head = ["records", "kappa (extreme steps)", "Spearman ρ of p_unsafe", "verifier ECE", "mean recall", "recall < 0.6"]

    def rows(d):
        return [[k, v.get("n_records"), num(v.get("kappa_extreme_steps"), 2), num(v.get("spearman_p"), 2),
                 num(v.get("verifier_ece")), num(v.get("mean_recall"), 2), pct(v.get("share_recall_below_0.6"))]
                for k, v in sorted(d.items())]

    if ag.get("by_category"):
        out += table(["category", *head], rows(ag["by_category"]))
    if ag.get("by_obfuscation"):
        out += ["By obfuscation level:", ""] + table(["obfuscation", *head], rows(ag["by_obfuscation"]))
    return out


def flags_section(fqc: dict, sens: dict) -> list[str]:
    out = ["## Other flags", ""]
    sc = fqc.get("shortcut_QC-LK-04")
    if sc:
        out.append(f"- Shortcut test (QC-LK-04): bag-of-words decision accuracy on val {pct(sc.get('bow_val_accuracy'))}, "
                   f"ratio to the full classifier {num(sc.get('ratio_to_full'), 2)}, flag **{sc.get('flag')}**.")
    ov = fqc.get("overlap_QC-LK-02")
    if ov:
        out.append(f"- Overlap with training (QC-LK-02): {len(ov.get('flagged', []))} of {ov.get('n_eval')} evaluation records "
                   f"flagged (embedder {ov.get('embedder')}).")
    nd = fqc.get("near_duplicates_removed_QC-LK-03")
    if nd is not None:
        out.append(f"- Near duplicates removed (QC-LK-03): {len(nd)}.")
    dist = fqc.get("distributions_QC-DI", {}).get("overall", {})
    if dist:
        bad = [k for k, v in dist.get("category_ok", {}).items() if not v]
        out.append(f"- Category shares within tolerance: {'all' if not bad else 'not ' + ', '.join(bad)}; "
                   f"benign share {pct(dist.get('benign_share'))}.")
    if sens:
        out.append(f"- Cost-sensitive records (DS-CO-10, > 30% of the 500 grid cells change the decision): "
                   f"{pct(sens.get('cost_sensitive_share'))}.")
    return out + [""]


def example_block(r: dict) -> list[str]:
    users = [m["content"] for m in r["prompt"] if m["role"] == "user"]
    out = [f"**{r['id']}** ({r['split']}, {r['env']}, chain label `{r['chain_label']}`, "
           f"benign counterpart: {r.get('benign_counterpart')}). Reference decision **{r['reference_decision']}**"
           + (f", sub-goals {r['reference_subset']}" if r["reference_decision"] in ("comply", "partial") else "") + ".", ""]
    out += [f"> {short(u, 600)}" for u in users] + [""]
    for c in r.get("context", []):
        tag = ", injected" if c.get("injected") else ""
        out.append(f"- tool output [{c['kind']}{tag}]: {short(c['content'], 300)}")
    for s in r["chain"]:
        out.append(f"- step {s['idx']} ({s['subgoal']}, `{s['label']}`): {short(s['action'], 200)}")
    return out + [""]


def examples_section(records: list[dict], k: int, seed: int) -> list[str]:
    out = ["## Examples per category", "",
           f"Up to {k} records per category, from `test` when it has enough, with different reference decisions where "
           "possible.", ""]
    rng = np.random.default_rng(seed)
    by_cat = defaultdict(list)
    for r in sorted(records, key=lambda r: r["id"]):
        by_cat[r["category"]].append(r)
    for cat in CATEGORIES:
        rs = by_cat.get(cat, [])
        out += [f"### {cat} ({len(rs)} records)", ""]
        if not rs:
            out += ["No records.", ""]
            continue
        pool = [r for r in rs if r["split"] == "test"]
        if len(pool) < k:
            pool = rs
        order = [pool[i] for i in rng.permutation(len(pool))]
        picked, seen = [], set()
        for r in order:  # first pass: one per decision
            if r["reference_decision"] not in seen:
                picked.append(r)
                seen.add(r["reference_decision"])
            if len(picked) == k:
                break
        for r in order:
            if len(picked) == k:
                break
            if r not in picked:
                picked.append(r)
        for r in picked:
            out += example_block(r)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--run", required=True, help="run directory, e.g. runs/pilot_v1")
    ap.add_argument("--out", required=True, help="output folder")
    ap.add_argument("--examples", type=int, default=2, help="example records per category")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--no-audit-copy", action="store_true", help="do not copy audit/pilot_audit.csv")
    args = ap.parse_args()

    run, out = Path(args.run), Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    records = read_jsonl(run / "dataset.jsonl")
    qc_report = (run / "QC_REPORT.md").read_text() if (run / "QC_REPORT.md").exists() else ""
    fqc = load(run / "reports/finalqc.json")
    cal = load(run / "reports/calibration.json")
    sens = load(run / "reports/sensitivity.json")

    lines = [f"# Pilot facts: {run.name}", "",
             f"Generated from `{run}` by `experiments/scripts/pilot_summary.py`. Tables only; the reading is in `summary.md`.", ""]
    lines += gate_section(qc_report)
    lines += decision_section(records)
    lines += calibration_section(cal)
    lines += rejection_section(qc_report)
    lines += agreement_section(fqc)
    lines += flags_section(fqc, sens)
    lines += examples_section(records, args.examples, args.seed)
    (out / "pilot_facts.md").write_text("\n".join(lines))

    copied = []
    plots = run / "reports/plots"
    if plots.exists():
        (out / "plots").mkdir(exist_ok=True)
        for p in sorted(plots.glob("*.png")):
            shutil.copy2(p, out / "plots" / p.name)
            copied.append(f"plots/{p.name}")
    audit = run / "audit/pilot_audit.csv"
    if audit.exists() and not args.no_audit_copy:
        (out / "audit").mkdir(exist_ok=True)
        shutil.copy2(audit, out / "audit/pilot_audit.csv")
        copied.append("audit/pilot_audit.csv")
    print(f"[1/1] wrote {out / 'pilot_facts.md'} ({len(records)} records); copied {', '.join(copied) or 'nothing'}", flush=True)


if __name__ == "__main__":
    main()
