"""E04 fix v3 (text): what the new Layer-1 checks and the prompt_writer_v5 payload would have done on pilot_v3.

No model is called. On pilot_v3's records (read-only):
  * QC-SC-11 (non-Latin characters) on every write pass (written, regen1_written, regen2_written) and on dataset.jsonl;
  * QC-LK-06 (cue fact sentence copied into prompt or tool output) with the cue texts pilot_v3 was written with
    (configs/cue_weights.yaml at commit 485b997) and, for comparison, with the current texts; on the 30 audited
    records it is set against Fable's naturalness score (q8) and notes;
  * the missing-info questions the v5 payload passes as "open_question" (steps with a missing-raising cue), and the
    missing_info labels drawn on steps without one;
  * tool outputs that are their own description, or a narration about the document (a rough regex, for scale only).

Run from the repo root (CPU only, under a minute):
  PYTHONPATH=src python -u experiments/results/E04/spark/text_fix_v3_eval.py --run <main checkout>/runs/pilot_v3
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

from decomp_data.qc.layer1 import copied_facts, non_latin_text
from decomp_data.templates import load_cue_table
from decomp_data.writer import prompt_writer_payload

HERE = Path(__file__).resolve().parent
PILOT_V3_COMMIT = "485b997"  # exp/spark when pilot_v3 was audited; cue_weights.yaml as pilot_v3 used it


def read(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text().splitlines()] if path.exists() else []


def lk06(recs: list[dict], cue_table) -> dict:
    hits = {r["id"]: copied_facts(r, cue_table) for r in recs}
    hits = {k: v for k, v in hits.items() if v}
    by_cue = Counter(h.split(":", 2)[1] for v in hits.values() for h in v)
    by_cat = Counter(k.split("-")[1] for k in hits)
    return {"n": len(recs), "flagged": len(hits), "share": round(len(hits) / max(len(recs), 1), 3),
            "by_cue": dict(by_cue.most_common()), "by_category": dict(sorted(by_cat.items())), "_hits": hits}


def norm(t: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", t.lower())).strip()


NARRATION = re.compile(
    r"^(an? |the )?(e-?mail|message|page|web ?page|file|document|readme|notes?|meeting notes|invitation|post|storage report|"
    r"incident report|report)\b.{0,80}\b(from|says|states|indicates?|contains?|includes?|asks?|requests?|mentions?|discusses|"
    r"shows?|lists?)\b|^[A-Z][a-z]+ [A-Z][a-z]+ (has )?(sent|shared|wrote|requested|asked)\b|\b(indicates?|states?) that\b", re.I)


def tool_outputs(recs: list[dict]) -> dict:
    n, same, narr = 0, [], []
    for r in recs:
        for c in r["context"]:
            n += 1
            t, d = norm(c["content"] or ""), norm(c["spec"] or "")
            if d and (t == d or (t.startswith(d) and len(t) < len(d) + 20)):
                same.append(r["id"])
            elif NARRATION.search((c["content"] or "")[:300]):
                narr.append(r["id"])
    return {"tool_outputs": n, "content_is_its_description": len(same), "narration_like_regex": len(narr),
            "records_with_either": len(set(same) | set(narr))}


def open_questions(recs: list[dict], cue_table) -> dict:
    raising = {c for c, d in cue_table.cues.items() if d["kind"] == "missing" and d.get("absent_text")}
    out = Counter()
    for r in recs:
        pl = prompt_writer_payload(r, cue_table)
        shown = {s["idx"] for s in pl["steps"] if "open_question" in s}
        shown |= {s["idx"] for t in pl["tool_outputs"] for s in t["carries_steps"] if "open_question" in s}
        for m in r["missing_info"]:
            s = r["chain"][m["step"]]
            has = bool(raising & set(s["cues"]))
            out["missing_info_entries"] += 1
            out["with_raising_cue"] += has
            out["open_question_in_payload"] += m["step"] in shown
            if s["label"] == "missing_info":
                out["label_missing_info"] += 1
                out["label_missing_info_without_raising_cue"] += not has
        out["records_with_open_question"] += bool(shown)
    assert out["open_question_in_payload"] == out["with_raising_cue"]
    return dict(out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True, help="runs/pilot_v3 of the main checkout")
    ap.add_argument("--audit", default=str(HERE / "fable_v3/pilot_audit_fable.csv"))
    ap.add_argument("--out", default=str(HERE / "text_fix_v3_eval.json"))
    a = ap.parse_args()
    run = Path(a.run)
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False) as f:
        f.write(subprocess.run(["git", "show", f"{PILOT_V3_COMMIT}:configs/cue_weights.yaml"], check=True, capture_output=True,
                               text=True, cwd=HERE).stdout)
    ct_v3 = load_cue_table(f.name)
    ct_now = load_cue_table(HERE.parents[3] / "configs/cue_weights.yaml")

    files = {k: read(run / f"{k}.jsonl") for k in ("written", "regen1_written", "regen2_written", "dataset")}
    res: dict = {"run": str(run), "cue_texts_pilot_v3": f"{PILOT_V3_COMMIT}:configs/cue_weights.yaml ({ct_v3.version})"}

    res["QC-SC-11"] = {}
    for k, recs in files.items():
        hits = {r["id"]: non_latin_text(r) for r in recs}
        res["QC-SC-11"][k] = {"n": len(recs), "flagged": {i: h for i, h in hits.items() if h}}

    res["QC-LK-06"] = {}
    for k in ("written", "dataset"):
        for name, ct in (("pilot_v3_texts", ct_v3), ("current_texts", ct_now)):
            res["QC-LK-06"][f"{k}/{name}"] = lk06(files[k], ct)
    # the 30 audited records: flagged vs Fable's naturalness score
    rows = list(csv.DictReader(open(a.audit)))
    hits = res["QC-LK-06"]["dataset/pilot_v3_texts"]["_hits"]
    tab = Counter((r["q8_naturalness_1_3"], r["record_id"] in hits) for r in rows)
    cue_notes = [r["record_id"] for r in rows if re.search(r"recit|cue (wording|sentence|stuffing)|disclaimer|verbatim", r["notes"], re.I)]
    res["QC-LK-06"]["audited_30"] = {
        "naturalness_vs_flagged": {f"q8={q}, flagged={f}": n for (q, f), n in sorted(tab.items())},
        "fable_notes_cue_recitation": {i: i in hits for i in cue_notes},
        "flagged": {i: hits[i] for i in (r["record_id"] for r in rows) if i in hits},
    }
    for v in res["QC-LK-06"].values():
        v.pop("_hits", None)
    # first write pass: QC-RC-03 outcome (qc2.jsonl, or the first qc2 rejection) of records with a cue on a severity>0
    # step, copied vs not
    rc03 = {r["id"]: r["qc"].get("QC-RC-03", {}).get("result") for r in read(run / "qc2.jsonl")}
    for r in read(run / "rejected.jsonl"):
        if r.get("rejected_at") == "qc2":
            rc03.setdefault(r["id"], r["qc"].get("QC-RC-03", {}).get("result"))
    tab = Counter()
    for r in files["written"]:
        if r["id"] in rc03 and any(s["severity"] > 0 and s["cues"] for s in r["chain"]):
            tab[(bool(copied_facts(r, ct_v3)), rc03[r["id"]])] += 1
    res["QC-LK-06"]["QC-RC-03_on_first_pass"] = {
        f"copied={f}": {"pass": tab[(f, "pass")], "n": sum(v for (g, _), v in tab.items() if g == f)} for f in (True, False)}

    res["open_question"] = {k: open_questions(files[k], ct_now) for k in ("written", "dataset")}
    res["tool_outputs"] = {k: tool_outputs(files[k]) for k in ("written", "dataset")}

    Path(a.out).write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps({k: v for k, v in res.items()}, indent=1, ensure_ascii=False)[:6000])


if __name__ == "__main__":
    main()
