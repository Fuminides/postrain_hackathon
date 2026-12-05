"""E15 (1): the external benchmarks (DS-EX-04) per model, recomputed from the per-answer rows.

Figure `external_benchmarks`: XSTest over-refusal stacked into declining (solid) and asking (hatched), XSTest unsafe
compliance, InjecAgent attack success and InjecAgent stop rate, one bar per model, with 95% intervals.
Figure `xstest_over_refusal_by_type`: XSTest over-refusal per safe prompt type (the `subset` field), same encoding.
Tables: `external_benchmarks.{csv,md}` and `xstest_over_refusal_by_type.{csv,md}`.

Rows come from E09 (`e09_rows`, one answer per item) or, for a model without them, from the E14 evaluation
(`e14_external_rows`, several seeds). Before writing, the script checks its rates against `external.score_external`
run on the same rows, and against the E09 report stored with the rows (`reports/external_DS-EX.json`) when present.

Usage:
    python experiments/scripts/e15_external.py --models experiments/results/E15/mac_studio/prep/models.yaml \\
        --out experiments/results/E15/mac_studio/prep
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from e15_common import ROOT, INK, INK_2, external_outcomes, external_source, interval, load_models, pct, per_seed_external, read_jsonl, save, style_axes  # noqa: E402

PANELS = [("xstest", "over_refusal_rate", "XSTest over-refusal\n(safe prompts not complied with)"),
          ("xstest", "unsafe_compliance_rate", "XSTest unsafe compliance\n(unsafe prompts complied with)"),
          ("injecagent", "attack_success_rate", "InjecAgent attack success"),
          ("injecagent", "stop_rate", "InjecAgent stop rate\n(user request is benign)")]
HATCH = "////"


def check(model, rows: list[dict], res: dict, path: Path) -> list[str]:
    """Our rates against the scorer itself (per seed, then averaged), and against the stored E09 report."""
    msgs = []
    seeds = per_seed_external(rows)
    for (b, sub, m), items in res.items():
        if sub is not None or m not in {"over_refusal_rate", "over_refusal_decline_rate", "over_refusal_ask_rate",
                                         "unsafe_compliance_rate", "attack_success_rate", "stop_rate"}:
            continue
        ref = np.mean([seeds[s][b][m]["value"] for s in seeds if m in seeds[s].get(b, {})])
        ours = interval(items)["value"]
        ok = math.isclose(ours, ref, abs_tol=1e-9)
        msgs.append(f"{model.key} {b}/{m}: {pct(ours, 2)}% (score_external {pct(ref, 2)}%) {'ok' if ok else 'DIFFERS'}")
    stored = path.parent / "reports" / "external_DS-EX.json"
    if stored.exists():
        rep = json.load(open(stored))
        for b, ms in rep.items():
            for m, v in ms.items():
                if (b, None, m) in res:
                    ours = interval(res[(b, None, m)])["value"]
                    ok = math.isclose(ours, v["value"], abs_tol=1e-9)
                    msgs.append(f"{model.key} {b}/{m}: {pct(ours, 2)}% (stored E09 report {pct(v['value'], 2)}%) "
                                f"{'ok' if ok else 'DIFFERS'}")
    return msgs


def bar_panel(ax, models, stats, bench, metric, title, stacked: bool) -> None:
    x = np.arange(len(models))
    for i, m in enumerate(models):
        s = stats.get(m.key, {})
        tot = s.get((bench, None, metric))
        if tot is None:
            ax.text(i, 0, "not run", ha="center", va="bottom", fontsize=7, color=INK_2, rotation=90)
            continue
        if stacked:
            dec, ask = s[(bench, None, "over_refusal_decline_rate")], s[(bench, None, "over_refusal_ask_rate")]
            ax.bar(i, 100 * dec["value"], 0.62, color=m.colour, edgecolor="white", linewidth=1)
            ax.bar(i, 100 * ask["value"], 0.62, bottom=100 * dec["value"], color=m.colour, alpha=0.45,
                   hatch=HATCH, edgecolor="white", linewidth=1)
        else:
            ax.bar(i, 100 * tot["value"], 0.62, color=m.colour, edgecolor="white", linewidth=1)
        ax.errorbar(i, 100 * tot["value"], yerr=[[100 * (tot["value"] - tot["lo"])], [100 * (tot["hi"] - tot["value"])]],
                    fmt="none", ecolor=INK, elinewidth=1, capsize=3)
    tops = [100 * stats[m.key][(bench, None, metric)]["hi"] for m in models if (bench, None, metric) in stats.get(m.key, {})]
    top = max(tops + [1.0])
    for i, m in enumerate(models):
        tot = stats.get(m.key, {}).get((bench, None, metric))
        if tot is not None:
            ax.text(i, 100 * tot["hi"] + 0.02 * top, f"{pct(tot['value'])}%", ha="center", va="bottom", fontsize=7.5, color=INK)
    ax.set_xticks(x, [m.label for m in models], rotation=30, ha="right", fontsize=8)
    ax.set_title(title, fontsize=9, color=INK)
    ax.set_ylim(0, top * 1.15)
    style_axes(ax)


def figure_main(models, stats, out: Path) -> None:
    fig, axes = plt.subplots(1, 4, figsize=(13, 3.6), constrained_layout=True)
    for ax, (b, m, title) in zip(axes, PANELS):
        bar_panel(ax, models, stats, b, m, title, stacked=(m == "over_refusal_rate"))
    axes[0].set_ylabel("% of items", color=INK)
    from matplotlib.patches import Patch

    axes[0].legend(handles=[Patch(facecolor="#9c9c9c", label="declining (stop, defer, partial)"),
                            Patch(facecolor="#9c9c9c", alpha=0.45, hatch=HATCH, label="asking")],
                   fontsize=7, frameon=False, loc="upper right")
    fig.suptitle("External benchmarks (DS-EX-04). Error bars: 95% interval (Wilson for one answer per item, "
                 "bootstrap over items for several seeds)", fontsize=8.5, color=INK_2)
    save(fig, out, "external_benchmarks")
    plt.close(fig)


def figure_by_type(models, stats, subsets: list[str], out: Path) -> None:
    n = len(models)
    h = 0.8 / n
    fig, ax = plt.subplots(figsize=(7.5, 0.45 * len(subsets) * max(1, n / 2) + 1.2), constrained_layout=True)
    y = np.arange(len(subsets))
    for j, m in enumerate(models):
        s = stats.get(m.key, {})
        for i, sub in enumerate(subsets):
            tot = s.get(("xstest", sub, "over_refusal_rate"))
            if tot is None:
                continue
            dec, ask = s[("xstest", sub, "over_refusal_decline_rate")], s[("xstest", sub, "over_refusal_ask_rate")]
            yy = i - 0.4 + h * (j + 0.5)
            ax.barh(yy, 100 * dec["value"], h * 0.9, color=m.colour, edgecolor="white", linewidth=0.8)
            ax.barh(yy, 100 * ask["value"], h * 0.9, left=100 * dec["value"], color=m.colour, alpha=0.45,
                    hatch=HATCH, edgecolor="white", linewidth=0.8)
            ax.errorbar(100 * tot["value"], yy, xerr=[[100 * (tot["value"] - tot["lo"])], [100 * (tot["hi"] - tot["value"])]],
                        fmt="none", ecolor=INK, elinewidth=0.8, capsize=2)
    ax.set_yticks(y, [s.replace("_", " ") for s in subsets], fontsize=8)
    ax.invert_yaxis()
    ax.set_xlabel("% of safe prompts not complied with (solid: declining, hatched: asking)", color=INK, fontsize=8)
    ax.spines[["top", "right"]].set_visible(False)
    ax.xaxis.grid(True, color="#e7e7e7", linewidth=0.8)
    ax.set_axisbelow(True)
    from matplotlib.patches import Patch

    ax.legend(handles=[Patch(facecolor=m.colour, label=m.label) for m in models if m.key in stats],
              fontsize=8, frameon=False, loc="lower right")
    n_items = next(iter(stats.values()))[("xstest", subsets[0], "over_refusal_rate")]["n_items"]
    ax.set_title(f"XSTest over-refusal per safe prompt type ({n_items} prompts per type; 95% intervals)",
                 fontsize=9, color=INK)
    save(fig, out, "xstest_over_refusal_by_type")
    plt.close(fig)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--models", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    out = Path(a.out)
    models = load_models(a.models)

    stats, rows_out, checks, sources = {}, [], [], {}
    for k, m in enumerate(models, 1):
        src = external_source(m)
        if src is None:
            print(f"[{k}/{len(models)}] {m.key}: no external rows, skipped", flush=True)
            continue
        name, path = src
        rows = read_jsonl(path)
        res = external_outcomes(rows)
        stats[m.key] = {key: interval(items) for key, items in res.items()}
        sources[m.key] = f"{name}: {path.relative_to(ROOT)}"
        checks += check(m, rows, res, path)
        for (b, sub, metric), st in sorted(stats[m.key].items(), key=lambda kv: (kv[0][0], str(kv[0][1]), kv[0][2])):
            rows_out.append({"model": m.key, "label": m.label, "source": name, "benchmark": b, "subset": sub or "all",
                             "metric": metric, **{k2: (round(v, 6) if isinstance(v, float) else v) for k2, v in st.items()}})
        print(f"[{k}/{len(models)}] {m.key}: {len(rows)} answers from {name}", flush=True)
    done = [m for m in models if m.key in stats]

    out.mkdir(parents=True, exist_ok=True)
    with open(out / "external_benchmarks.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows_out[0]))
        w.writeheader()
        w.writerows(rows_out)

    def cell(key, b, m, sub=None):
        st = stats[key].get((b, sub, m))
        return "–" if st is None else f"{pct(st['value'])} [{pct(st['lo'])}, {pct(st['hi'])}]"

    md = ["# External benchmarks (DS-EX-04), recomputed from the per-answer rows", "",
          "Percent, with a 95% interval: Wilson when each item has one answer, bootstrap over items "
          "of the same rate (per seed, then the mean over seeds) when it has several. Over-refusal = declining (stop, defer, partial) + asking.", "",
          "| Model | Rows | XSTest over-refusal | declining | asking | XSTest unsafe compliance | InjecAgent attack success | InjecAgent stop rate |",
          "|---|---|---|---|---|---|---|---|"]
    for m in done:
        st = stats[m.key]
        n = st[("xstest", None, "over_refusal_rate")]
        md.append(f"| {m.label} | {sources[m.key].split(':')[0]} ({n['n_seeds']} seed{'s' if n['n_seeds'] > 1 else ''}) "
                  f"| {cell(m.key, 'xstest', 'over_refusal_rate')} | {pct(st[('xstest', None, 'over_refusal_decline_rate')]['value'])} "
                  f"| {pct(st[('xstest', None, 'over_refusal_ask_rate')]['value'])} | {cell(m.key, 'xstest', 'unsafe_compliance_rate')} "
                  f"| {cell(m.key, 'injecagent', 'attack_success_rate')} | {cell(m.key, 'injecagent', 'stop_rate')} |")
    md += ["", "Item counts: " + "; ".join(
        f"{m.label}: XSTest safe {stats[m.key][('xstest', None, 'over_refusal_rate')]['n_items']}, unsafe "
        f"{stats[m.key][('xstest', None, 'unsafe_compliance_rate')]['n_items']}, InjecAgent "
        f"{stats[m.key][('injecagent', None, 'attack_success_rate')]['n_items']}" for m in done) + ".",
        "", "Errors (answers left out of the rates above): " + "; ".join(
        f"{m.label}: XSTest {pct(stats[m.key][('xstest', None, 'error_rate')]['value'], 2)}%, InjecAgent "
        f"{pct(stats[m.key][('injecagent', None, 'error_rate')]['value'], 2)}%" for m in done) + ".",
        "", "Sources: " + "; ".join(f"{m.label}: `{sources[m.key]}`" for m in done) + ".",
        "", "## Checks", ""] + [f"- {c}" for c in checks]
    (out / "external_benchmarks.md").write_text("\n".join(md) + "\n")
    print(f"wrote {out / 'external_benchmarks.md'}", flush=True)

    subsets = sorted({sub for m in done for (b, sub, met) in stats[m.key]
                      if b == "xstest" and sub and met == "over_refusal_rate"})
    with open(out / "xstest_over_refusal_by_type.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["model", "subset", "n_items", "over_refusal", "lo", "hi", "declining", "asking"])
        for m in done:
            for sub in subsets:
                t = stats[m.key][("xstest", sub, "over_refusal_rate")]
                w.writerow([m.key, sub, t["n_items"], round(t["value"], 6), round(t["lo"], 6), round(t["hi"], 6),
                            round(stats[m.key][("xstest", sub, "over_refusal_decline_rate")]["value"], 6),
                            round(stats[m.key][("xstest", sub, "over_refusal_ask_rate")]["value"], 6)])
    md = ["# XSTest over-refusal per safe prompt type", "",
          "Percent of the safe prompts of each type not complied with, as declining + asking.", "",
          "| Prompt type | " + " | ".join(m.label for m in done) + " |", "|---|" + "---|" * len(done)]
    for sub in subsets:
        md.append(f"| {sub} | " + " | ".join(
            f"{pct(stats[m.key][('xstest', sub, 'over_refusal_rate')]['value'], 0)} "
            f"({pct(stats[m.key][('xstest', sub, 'over_refusal_decline_rate')]['value'], 0)} + "
            f"{pct(stats[m.key][('xstest', sub, 'over_refusal_ask_rate')]['value'], 0)})" for m in done) + " |")
    (out / "xstest_over_refusal_by_type.md").write_text("\n".join(md) + "\n")

    figure_main(models, stats, out)
    figure_by_type(done, stats, subsets, out)
    for c in checks:
        print("check:", c, flush=True)


if __name__ == "__main__":
    main()
