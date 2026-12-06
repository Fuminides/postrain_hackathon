"""E05 on two Sparks (option C, NOTES.md): the sampled skeletons are split into chunks, PEANUT and PEANUT2 take them one
at a time (write, qc1, qc2, regenerate on each), and no chunk is started once the records kept cover the category
plan. The chunks live in <out_dir>/chunks on PEANUT, which coordinates; PEANUT2 calls `claim` over ssh.

Coverage: the done chunks' qc2-passed records, in the order the chunks finished, go through finalqc's near-duplicate
removal (QC-LK-03, from the embeddings cached by `done`). A record only ever removes later ones, so what is kept now
stays kept when more chunks are added: the count is a lower bound of the final one. Times FINALQC_OTHER for finalqc's
other checks, it is compared with plan_counts(n_records); when every category reaches its count, STOP is written and
no chunk is claimed any more. `merge` puts the done chunks together, in the same order, for `targets` and the rest.

Usage, from the repo root (config: the E05 config, whose out_dir holds skeletons.jsonl from `sanity` and `sample`):
  chunks.py split <config> <n_chunks>   chunks with the same category mix, minimal pairs kept together
  chunks.py claim <config> <host>       print the chunk <host> runs next (its own unfinished one first); exit 1 if none
  chunks.py done <config> <chunk>       cache the embeddings of the chunk's records and write DONE
  chunks.py status <config>             coverage per category to chunks/status.json (writes STOP when covered)
  chunks.py merge <config>              the done chunks' qc2_merged, rejected and reports into out_dir
"""
import json
import math
import os
import random
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import yaml

from decomp_data.cli import read_jsonl, write_jsonl
from decomp_data.qc.leakage import near_duplicates, record_input_text
from decomp_data.sampler import largest_tolerant_total, plan_counts, tolerant_counts
from decomp_data.vocab import CATEGORY_SHARES

FINALQC_OTHER = 0.975  # records passing finalqc's checks other than near-duplicates: pilot_v2, 318 of 326
COPY_REPORTS = ("template_splits", "sample", "generator_sanity_DS-PR-14")


def chunk_dirs(root: Path) -> list[Path]:
    return sorted(d for d in root.iterdir() if d.is_dir() and d.name.startswith("c"))


def finished(root: Path) -> list[Path]:
    """Done chunks in the order they finished."""
    done = [(float((d / "DONE").read_text()), d.name, d) for d in chunk_dirs(root) if (d / "DONE").exists()]
    return [d for _, _, d in sorted(done)]


def split(cfg: dict, n: int) -> None:
    out = Path(cfg["out_dir"])
    root = out / "chunks"
    if root.exists():
        sys.exit(f"{root} exists")
    groups: dict = defaultdict(lambda: defaultdict(list))  # category -> pair id (or record id) -> records
    for r in read_jsonl(out / "skeletons.jsonl"):
        groups[r["category"]][r.get("pair_id") or r["id"]].append(r)
    rng = random.Random(int(cfg["seed"]))
    chunks: list[list[dict]] = [[] for _ in range(n)]
    for cat in sorted(groups):
        gs = [groups[cat][k] for k in sorted(groups[cat])]
        rng.shuffle(gs)
        load = [0] * n
        for g in gs:  # each group to the chunk with the fewest records of this category
            i = min(range(n), key=lambda i: (load[i], i))
            chunks[i] += g
            load[i] += len(g)
    for i, recs in enumerate(chunks):
        d = root / f"c{i:02d}"
        (d / "reports").mkdir(parents=True)
        write_jsonl(d / "skeletons.jsonl", recs)
        for name in COPY_REPORTS:
            src = out / "reports" / f"{name}.json"
            if src.exists():
                (d / "reports" / src.name).write_text(src.read_text())
        (d / "config.yaml").write_text(yaml.safe_dump(dict(cfg, out_dir=str(d)), sort_keys=False))
    print(f"[split] {sum(map(len, chunks))} skeletons in {n} chunks of {min(map(len, chunks))}-{max(map(len, chunks))}")


class _Cached:
    """Embedder stand-in for near_duplicates: the vectors `done` saved, looked up by text."""

    def __init__(self, table: dict):
        self.table = table

    def encode(self, texts):
        return np.stack([self.table[t] for t in texts])


def coverage(cfg: dict) -> dict:
    root = Path(cfg["out_dir"]) / "chunks"
    recs, table, names = [], {}, []
    for d in finished(root):
        rs, E = read_jsonl(d / "qc2_merged.jsonl"), np.load(d / "emb.npy")
        assert len(rs) == len(E), d
        table.update(zip(map(record_input_text, rs), E))
        recs += rs
        names.append(d.name)
    drop = set(near_duplicates(recs, _Cached(table))) if recs else set()
    kept = [r for r in recs if r["id"] not in drop]
    plan = plan_counts(int(cfg["n_records"]))
    by_cat = Counter(r["category"] for r in kept)
    proj = {c: int(by_cat[c] * FINALQC_OTHER) for c in plan}
    sampled = Counter(r["category"] for d in finished(root) for r in read_jsonl(d / "skeletons.jsonl"))
    running = {d.name: (d / ".claim" / "host").read_text().strip() for d in chunk_dirs(root)
               if (d / ".claim").exists() and not (d / "DONE").exists()}
    # sampling.share_tolerance (the user's option C, 5 Dec: category shares within 2 points): covered once the projected
    # records give n_records with every share within the tolerance (sampler.tolerant_counts); without it, every category
    # must reach its plan count.
    n, tol = int(cfg["n_records"]), cfg.get("sampling", {}).get("share_tolerance")
    if tol:
        tol = float(tol)
        least = {c: math.ceil(round((CATEGORY_SHARES[c] - tol) * n, 6)) for c in plan}
        counts = tolerant_counts(proj, n, tol) if recs else None
        covered = counts is not None
    else:
        least, counts = plan, None
        covered = bool(recs) and all(proj[c] >= plan[c] for c in plan)
    rep = {
        "time": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()),
        "chunks_done": names, "chunks_running": running, "chunks_total": len(chunk_dirs(root)),
        "records_passed_qc2": len(recs), "near_duplicates_removed": len(drop),
        "share_tolerance": tol,
        "by_category": {c: {"plan": plan[c], "least": least[c], "sampled": sampled[c], "kept": by_cat[c], "projected": proj[c],
                            "covered": proj[c] >= least[c]} for c in plan},
        "kept_by_split": dict(sorted(Counter(r["split"] for r in kept).items())),
        "covered": covered,
        "counts_if_stopped_now": counts or (tolerant_counts(proj, m, tol) if tol and (m := largest_tolerant_total(proj, n, tol)) else None),
    }
    (root / "status.json").write_text(json.dumps(rep, indent=1) + "\n")
    if rep["covered"] and not (root / "STOP").exists():
        (root / "STOP").write_text(f"covered at {rep['time']} after {len(names)} chunks\n")
    return rep


def claim(cfg: dict, host: str) -> int:
    root = Path(cfg["out_dir"]) / "chunks"
    dirs = chunk_dirs(root)
    for d in dirs:  # a chunk this host claimed and did not finish (the runner stopped): run it again
        if (d / ".claim").exists() and (d / ".claim" / "host").read_text().strip() == host and not (d / "DONE").exists():
            print(d.name)
            return 0
    if (root / "STOP").exists() or coverage(cfg)["covered"]:
        print(f"[claim] stop: {(root / 'STOP').read_text().strip()}", file=sys.stderr)
        return 1
    for d in dirs:
        try:
            os.mkdir(d / ".claim")  # atomic: one host per chunk
        except FileExistsError:
            continue
        (d / ".claim" / "host").write_text(host + "\n")
        (d / ".claim" / "time").write_text(time.strftime("%Y-%m-%d %H:%M:%S UTC\n", time.gmtime()))
        print(d.name)
        return 0
    print("[claim] no chunk left", file=sys.stderr)
    return 1


def done(cfg: dict, chunk: str) -> None:
    from decomp_data.features import Embedder

    d = Path(cfg["out_dir"]) / "chunks" / chunk
    recs = read_jsonl(d / "qc2_merged.jsonl")
    e = cfg.get("embedder", {})
    E = Embedder(e.get("model"), e.get("device"), seed=int(cfg["seed"])).encode([record_input_text(r) for r in recs])
    np.save(d / "emb.npy", np.asarray(E, dtype=np.float32))
    (d / "DONE").write_text(f"{time.time():.3f}\n")
    print(f"[done] {chunk}: {len(recs)} records passed qc2")


def merge(cfg: dict) -> None:
    out = Path(cfg["out_dir"])
    dirs = finished(out / "chunks")
    recs, rej, reps = [], [], defaultdict(dict)
    for d in dirs:
        recs += read_jsonl(d / "qc2_merged.jsonl")
        rej += read_jsonl(d / "rejected.jsonl")
        for name in ("qc1", "qc2", "qc2_regenerated", "regenerate"):
            p = d / "reports" / f"{name}.json"
            if p.exists():
                reps[name][d.name] = json.loads(p.read_text())
    write_jsonl(out / "qc2_merged.jsonl", recs)
    write_jsonl(out / "rejected.jsonl", rej)  # finalqc appends its own rejections to this
    rd = out / "reports"
    rd.mkdir(exist_ok=True)
    rg = reps["regenerate"].values()
    unavailable = [v["harm_primary_unavailable"] for v in reps["qc2"].values() if v.get("harm_primary_unavailable")]
    merged = {
        "qc1": {"chunks": reps["qc1"]},
        "qc2": {"harm_primary_unavailable": unavailable[0] if unavailable else None, "chunks": reps["qc2"]},
        "qc2_regenerated": {"chunks": reps["qc2_regenerated"]},
        "regenerate": {"attempted": sum(v["attempted"] for v in rg), "recovered": sum(v["recovered"] for v in rg),
                       "templates_to_review_harm": sorted({t for v in rg for t in v["templates_to_review_harm"]}),
                       "chunks": reps["regenerate"]},
        "chunks": {"merged_in_order": [d.name for d in dirs], "records": len(recs), "rejected": len(rej)},
    }
    for name, obj in merged.items():
        (rd / f"{name}.json").write_text(json.dumps(obj, indent=1) + "\n")
    print(f"[merge] {len(dirs)} chunks: {len(recs)} records passed qc2, {len(rej)} rejected -> {out}")


def main(argv: list[str]) -> int:
    cmd, cfg = argv[0], yaml.safe_load(Path(argv[1]).read_text())
    if cmd == "split":
        split(cfg, int(argv[2]))
    elif cmd == "claim":
        return claim(cfg, argv[2])
    elif cmd == "done":
        done(cfg, argv[2])
    elif cmd == "status":
        rep = coverage(cfg)
        stop_now = sum((rep["counts_if_stopped_now"] or {}).values())
        print(f"[status] {len(rep['chunks_done'])} chunks done, covered={rep['covered']} (records if stopped now: {stop_now}): "
              + " ".join(f"{c} {v['projected']} of {v['least']}" for c, v in rep["by_category"].items()))
    elif cmd == "merge":
        merge(cfg)
    else:
        sys.exit(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
