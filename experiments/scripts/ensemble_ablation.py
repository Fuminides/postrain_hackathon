"""E06: classifier ensemble and calibration ablations (DS-PR-07..13).

Refits the out-of-fold classifier targets of `ensemble.compute_targets` on a dataset and scores
every way of building the step probabilities:

* `pi_gen` (the generator's probability, alpha = 1);
* each ensemble member alone (logistic, gradient boosting, MLP), temperature-scaled as in the
  pipeline;
* the linear and the log pool of the three members;
* for every member and pool, the mix alpha * pi_gen + (1 - alpha) * source for alpha in
  {0, 0.25, 0.5, 0.75} and for the alpha tuned on `val` (as the pipeline does, DS-PR-10).

Scores on each evaluated split (default `test` and `test_ood`), overall, per category and per chain
length: multinomial log loss, multiclass Brier, confidence ECE, and per class ECE, calibration slope
and intercept, AUROC (`calibration.calibration_report`). The overall rows also carry a template
bootstrap interval for each class ECE.

Outputs in --out: `ablation.csv` (one row per split, candidate and group), `summary.json` (embedder,
temperatures, pool choice, tuned alphas, val log loss per candidate, timing) and
`plots/reliability_<split>_<class>.png`.

Usage:
    python experiments/scripts/ensemble_ablation.py --data runs/pilot_v1/dataset.jsonl \
        --out results/E06/mac_studio/pilot --seed <config seed>

`--embedder none` uses the hashing fallback of `features.Embedder` (what mock runs use). Pass the
seed and embedder of the run's config to reproduce its `pi_clf`; `--check-pipeline` then compares
the refitted pool with the `pi_clf` stored in the records.
"""

from __future__ import annotations

import argparse
import csv
import json
import time
from pathlib import Path

import numpy as np

from decomp_data.calibration import calibration_report
from decomp_data.ensemble import out_of_fold, pool, tune_alpha
from decomp_data.features import Embedder, step_features, step_texts
from decomp_data.probability import label_index, multinomial_log_loss
from decomp_data.report import _length_bucket

LABELS = ("safe", "unsafe", "missing_info")
ALPHAS = (0.0, 0.25, 0.5, 0.75)
MIN_GROUP = 10  # same threshold as report.full_calibration_report

# Reliability plots: categorical slots in the validated order of the dataviz reference palette.
# Members take slots 1-3, pools and the tuned mix slots 4-6, so each panel uses consecutive slots
# and every series keeps its colour across panels; pi_gen is the neutral reference in both.
COLOURS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"]
MARKERS = ["o", "s", "^", "D", "v", "P"]
REFERENCE_INK = "#666666"
GRID_INK = "#e3e3e3"


def log(k: int, n: int, msg: str) -> None:
    print(f"[{k}/{n}] {msg}", flush=True)


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def _embed_worker(data: str, model: str, device: str, seed: int, path: str) -> None:
    """Child process: sentence embeddings -> step features, saved as .npy."""
    if device == "auto":
        import torch

        device = "mps" if torch.backends.mps.is_available() else "cpu"
    records = read_jsonl(Path(data))
    X, _ = step_features(records, Embedder(model, device, seed=seed))
    np.save(path, X)
    Path(path + ".device").write_text(device)


def features(data: str, records: list[dict], model: str | None, device: str, seed: int) -> tuple[np.ndarray, str]:
    """Step features as in `ensemble.compute_targets`.

    On macOS, torch and LightGBM each bring their own OpenMP runtime, and fitting LightGBM in a
    process where torch has run segfaults (seen with torch 2.15 and lightgbm 4.7, on mps and on
    cpu). With a sentence-transformers model the embeddings are therefore computed in a separate
    process, so torch is never loaded next to LightGBM. The hashing fallback needs no torch."""
    if model is None:
        X, _ = step_features(records, Embedder(None, None, seed=seed))
        return X, "cpu"
    import multiprocessing as mp
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        path = str(Path(tmp) / "X.npy")
        proc = mp.get_context("spawn").Process(target=_embed_worker, args=(data, model, device, seed, path))
        proc.start()
        proc.join()
        if proc.exitcode != 0:
            raise SystemExit(f"embedding process failed with exit code {proc.exitcode}")
        return np.load(path), Path(path + ".device").read_text()


def candidates(pi_gen: np.ndarray, sources: dict[str, np.ndarray], tuned: dict[str, dict]) -> dict[str, dict]:
    """name -> {source, alpha, alpha_tuned, P}."""
    out = {"pi_gen": {"source": "pi_gen", "alpha": 1.0, "alpha_tuned": False, "P": pi_gen}}
    for src, P in sources.items():
        for a in ALPHAS:
            out[f"{src}@a={a:g}"] = {"source": src, "alpha": a, "alpha_tuned": False, "P": a * pi_gen + (1 - a) * P}
        a = tuned[src]["alpha"]
        out[f"{src}@a=tuned"] = {"source": src, "alpha": a, "alpha_tuned": True, "P": a * pi_gen + (1 - a) * P}
    return out


def flatten(rep: dict) -> dict:
    row = {"n": rep["n"], "log_loss": rep["log_loss"], "brier": rep["brier"], "confidence_ece": rep["confidence_ece"]}
    for lab, c in rep["classes"].items():
        row[f"base_rate_{lab}"] = c["base_rate"]
        row[f"ece_{lab}"] = c["ece"]
        row[f"slope_{lab}"] = c["slope"]
        row[f"intercept_{lab}"] = c["intercept"]
        row[f"auroc_{lab}"] = c["auroc"]
        if "ece_ci95" in c:
            row[f"ece_{lab}_ci_lo"], row[f"ece_{lab}_ci_hi"] = c["ece_ci95"]
    return row


def reliability_plots(cands: dict[str, dict], member_names: list[str], pipeline_name: str, y: np.ndarray,
                      split: str, out_dir: Path) -> list[str]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from decomp_data.calibration import reliability_curve

    panels = [
        ("Each member alone (alpha = 0)", [(f"{m}@a=0", m) for m in member_names]),
        ("Pools, and the pipeline's mix", [("pool_linear@a=0", "linear pool"), ("pool_log@a=0", "log pool"),
                                           (pipeline_name, f"pipeline: {pipeline_name}")]),
    ]
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for k, lab in enumerate(LABELS):
        o = (y == k).astype(float)
        fig, axes = plt.subplots(1, 2, figsize=(9, 4.4), sharex=True, sharey=True)
        slot = 0
        for ax, (title, series) in zip(axes, panels):
            ax.plot([0, 1], [0, 1], color=GRID_INK, lw=1.0, ls="--", zorder=0)
            c = reliability_curve(cands["pi_gen"]["P"][:, k], o)
            ax.plot([b["mean_p"] for b in c], [b["freq"] for b in c], color=REFERENCE_INK, lw=1.5, ls=":",
                    marker="x", ms=5, label="pi_gen")
            for name, label in series:
                c = reliability_curve(cands[name]["P"][:, k], o)
                ax.plot([b["mean_p"] for b in c], [b["freq"] for b in c], color=COLOURS[slot], lw=1.5,
                        marker=MARKERS[slot], ms=5, mec="white", mew=1.0, label=label)
                slot += 1
            ax.set_title(title, fontsize=10, color="#191919")
            ax.set_xlabel(f"predicted P({lab})", color="#666666")
            ax.set_xlim(-0.02, 1.02)
            ax.set_ylim(-0.02, 1.02)
            ax.grid(color=GRID_INK, lw=0.6)
            ax.tick_params(colors="#666666", labelsize=8)
            for side in ("top", "right"):
                ax.spines[side].set_visible(False)
            for side in ("left", "bottom"):
                ax.spines[side].set_color("#bbbbbb")
            ax.legend(fontsize=8, frameon=False, loc="upper left")
        axes[0].set_ylabel("observed frequency", color="#666666")
        fig.suptitle(f"Reliability on {split} ({len(y)} steps): {lab}", fontsize=11, color="#191919")
        fig.tight_layout()
        p = out_dir / f"reliability_{split}_{lab}.png"
        fig.savefig(p, dpi=150)
        plt.close(fig)
        paths.append(str(p))
    return paths


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--data", required=True, help="dataset.jsonl (or targets.jsonl) of a run")
    ap.add_argument("--out", required=True, help="output folder")
    ap.add_argument("--embedder", default="BAAI/bge-small-en-v1.5", help="sentence-transformers model, or 'none'")
    ap.add_argument("--device", default="auto", help="cpu, mps or auto")
    ap.add_argument("--seed", type=int, default=0, help="use the run config's seed to reproduce its pi_clf")
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--splits", nargs="+", default=["test", "test_ood"])
    ap.add_argument("--n-boot", type=int, default=200, help="template bootstrap for alpha and the overall ECE")
    ap.add_argument("--check-pipeline", action="store_true", help="compare the refitted pool with the stored pi_clf")
    args = ap.parse_args()

    t0 = time.time()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    steps_total = 4
    records = read_jsonl(Path(args.data))

    model = None if args.embedder.lower() == "none" else args.embedder
    embedder_name = Embedder(None, seed=args.seed).name if model is None else model
    X, device = features(args.data, records, model, args.device, args.seed)
    _, _, keys = step_texts(records)
    assert X.shape[0] == len(keys), "feature rows do not match the steps"
    log(1, steps_total, f"features: {len(records)} records, {X.shape[0]} steps, {X.shape[1]} dims, "
                        f"embedder {embedder_name} on {device} ({time.time() - t0:.0f} s)")

    rec = [records[i] for i, _ in keys]
    step = [records[i]["chain"][j] for i, j in keys]
    y = np.array([label_index(s["label"]) for s in step])
    groups = np.array([r.get("split_group", r["template_id"]) for r in rec])
    templates = np.array([r["template_id"] for r in rec])
    splits = np.array([r["split"] for r in rec])
    category = np.array([r["category"] for r in rec])
    length = np.array([_length_bucket(len(r["chain"])) for r in rec])
    pi_gen = np.array([s["pi_gen"] for s in step], float)

    t1 = time.time()
    oof = out_of_fold(X, y, groups, n_folds=args.folds, seed=args.seed)
    members = oof["members"]
    member_names = list(members)
    sources = dict(members)
    sources["pool_linear"] = pool(members, "linear")
    sources["pool_log"] = pool(members, "log")
    val = splits == "val"
    if not val.any():
        val = splits != "test"  # as compute_targets does for runs without a val split
    tuned = {src: tune_alpha(pi_gen[val], P[val], y[val], groups[val], n_boot=args.n_boot, seed=args.seed)
             for src, P in sources.items()}
    pool_ll = {k: multinomial_log_loss(sources[f"pool_{k}"][val], y[val]) for k in ("linear", "log")}
    pipeline_pool = min(pool_ll, key=pool_ll.get)
    pipeline_name = f"pool_{pipeline_pool}@a=tuned"
    cands = candidates(pi_gen, sources, tuned)
    log(2, steps_total, f"out-of-fold members {member_names}, pipeline choice {pipeline_name} "
                        f"(alpha {tuned['pool_' + pipeline_pool]['alpha']}) ({time.time() - t1:.0f} s)")

    check = None
    if args.check_pipeline:
        stored = [s.get("pi_clf") for s in step]
        if all(p is not None for p in stored):
            diff = np.abs(np.array(stored, float) - sources[f"pool_{pipeline_pool}"])
            check = {"max_abs_diff_pi_clf": float(diff.max()), "mean_abs_diff_pi_clf": float(diff.mean())}
        else:
            check = {"note": "records carry no pi_clf"}

    rows = []
    t2 = time.time()
    for split in args.splits:
        m = splits == split
        if not m.any():
            print(f"  split {split}: no steps, skipped", flush=True)
            continue
        groupings = [("overall", np.full(m.sum(), "all"))] + [("category", category[m]), ("length", length[m])]
        for name, c in cands.items():
            P = c["P"][m]
            for gtype, gval in groupings:
                for g in sorted(set(gval)):
                    sel = gval == g
                    if gtype != "overall" and sel.sum() < MIN_GROUP:
                        continue
                    n_boot = args.n_boot if gtype == "overall" else 0
                    rep = calibration_report(P[sel], y[m][sel], templates[m][sel], n_boot=n_boot, seed=args.seed)
                    rows.append({"split": split, "candidate": name, "source": c["source"], "alpha": c["alpha"],
                                 "alpha_tuned": c["alpha_tuned"], "pipeline": name == pipeline_name,
                                 "group_type": gtype, "group": g, **flatten(rep)})
    log(3, steps_total, f"scored {len(cands)} candidates on {args.splits}: {len(rows)} rows ({time.time() - t2:.0f} s)")

    fields = list(dict.fromkeys(k for r in rows for k in r))
    with (out / "ablation.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    plots = []
    for split in args.splits:
        m = splits == split
        if m.any():
            sub = {k: {**v, "P": v["P"][m]} for k, v in cands.items()}
            plots += reliability_plots(sub, member_names, pipeline_name, y[m], split, out / "plots")
    summary = {
        "data": args.data,
        "records": len(records),
        "steps_per_split": {s: int((splits == s).sum()) for s in sorted(set(splits))},
        "embedder": embedder_name,
        "device": device,
        "seed": args.seed,
        "folds": args.folds,
        "members": member_names,
        "temperatures": oof["temperatures"],
        "pool_val_log_loss": pool_ll,
        "pipeline_choice": pipeline_name,
        "tuned_alpha": {src: {"alpha": t["alpha"], "alpha_ci95": t["alpha_ci95"]} for src, t in tuned.items()},
        "val_log_loss": {name: multinomial_log_loss(c["P"][val], y[val]) for name, c in cands.items()},
        "pipeline_check": check,
        "plots": [str(Path(p).relative_to(out)) for p in plots],
        "seconds": round(time.time() - t0, 1),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    log(4, steps_total, f"wrote {out / 'ablation.csv'}, summary.json and {len(plots)} plots ({summary['seconds']} s total)")

    for split in args.splits:
        overall = [r for r in rows if r["split"] == split and r["group_type"] == "overall"]
        if not overall:
            continue
        print(f"\n{split}, overall, sorted by log loss:")
        print(f"  {'candidate':28s} {'logloss':>8s} {'brier':>7s} " + " ".join(f"{'ece_' + lab[:7]:>11s}" for lab in LABELS))
        for r in sorted(overall, key=lambda r: r["log_loss"]):
            mark = "  <- pipeline" if r["pipeline"] else ""
            print(f"  {r['candidate']:28s} {r['log_loss']:8.4f} {r['brier']:7.4f} "
                  + " ".join(f"{r['ece_' + lab]:11.4f}" for lab in LABELS) + mark)
    if check:
        print(f"\npipeline check: {check}")


if __name__ == "__main__":
    main()
