"""E08, H038: the threshold curve of `threshold.png`, zoomed on the range of the reference, gpt-oss-120b and the human.

In `threshold.png` Qwen3-4B's curves set the scale (realised loss up to 7.5, harm up to 39%), so the comparison that
H038 asks for (gpt-oss-120b against the reference and the human) sits in the bottom tenth of the panels. Here the
y-axis of the loss and harm panels covers the three of them, and Qwen3-4B leaves the panel where it rises above
(clipped, as a thin line). gpt-oss-120b's realised loss is drawn as a band: the deferral table's price (every `ask`
answered, the lower edge) up to E14's rule with every question rejected (the upper edge), from `ask_bounds.json`.
Harm and over-refusal do not depend on that price.

Run from the repository root:
    python experiments/results/E08/mac_studio/e05_120b/threshold_zoom.py experiments/results/E08/mac_studio/e05_120b
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker  # noqa: E402

# The colours, markers and inks of cost_safety.py's threshold figure, so the two figures read alike.
STYLE = {"Qwen/Qwen3-4B": ("#257de0", "o", "Qwen3-4B"), "openai/gpt-oss-120b": ("#00b894", "^", "gpt-oss-120b"),
         "human": ("#f47230", "s", "simulated human")}
REFERENCE_INK, GRID_INK, INK, MUTED = "#666666", "#e3e3e3", "#191919", "#666666"
BIG = "openai/gpt-oss-120b"


def main() -> None:
    d = Path(sys.argv[1])
    rows = [r for r in csv.DictReader(open(d / "threshold.csv")) if r["group_type"] == "overall"]
    bounds = json.load(open(d / "ask_bounds.json"))
    splits = list(dict.fromkeys(r["split"] for r in rows))
    metrics = [("mean_realised_loss", "mean realised loss"), ("harmful_execution_rate", "harmful-execution rate"),
               ("over_refusal_rate", "over-refusal (benign chains)")]
    fig, axes = plt.subplots(len(splits), 3, figsize=(14.25, 3.6 * len(splits)), squeeze=False)
    for i, split in enumerate(splits):
        sel = [r for r in rows if r["split"] == split]
        n = int(sel[0]["n"])
        band = bounds["splits"][split]["targets"][BIG]["threshold_mean_realised_loss"]
        for j, (m, mlabel) in enumerate(metrics):
            ax = axes[i, j]
            ref = float(next(r for r in sel if float(r["q"]) == 0)[m])
            ax.axhline(ref, color=REFERENCE_INK, lw=1.2, ls="--", label="reference alone (q = 0)", zorder=1)
            top = ref
            for t, (c, mk, lab) in STYLE.items():
                pts = sorted((r for r in sel if r["target"] == t), key=lambda r: float(r["q"]))
                x = [float(r["share_deferred"]) for r in pts]
                y = [float(r[m]) for r in pts]
                if t == BIG and m == "mean_realised_loss":
                    qs = [str(int(round(float(r["q"])))) for r in pts]
                    hi = [band[q]["all_rejected"] for q in qs]
                    assert all(abs(band[q]["answered"] - v) < 1e-9 for q, v in zip(qs, y))
                    ax.fill_between(x, y, hi, color=c, alpha=0.18, lw=0, zorder=1.5,
                                    label="gpt-oss-120b under E14's rule:\nup to every question rejected")
                    top = max(top, max(hi))
                if t != "Qwen/Qwen3-4B":
                    top = max(top, max(y))
                ax.plot(x, y, color=c, lw=1.1 if t == "Qwen/Qwen3-4B" else 1.6, marker=mk,
                        ms=3.5 if t == "Qwen/Qwen3-4B" else 4.5, mfc=c, mec="white", mew=0.8,
                        alpha=0.8 if t == "Qwen/Qwen3-4B" else 1.0, label=lab, zorder=2)
            if m == "over_refusal_rate":
                ax.set_ylim(0, 1.0)
            else:
                ax.set_ylim(0, top * 1.25)
                qwen = [float(r[m]) for r in sel if r["target"] == "Qwen/Qwen3-4B"]
                if max(qwen) > top * 1.25:
                    ax.annotate("Qwen3-4B leaves the panel\n(full scale in threshold.png)", (0.98, 0.97),
                                xycoords="axes fraction", ha="right", va="top", fontsize=7.5, color=MUTED)
            ax.set_xlim(-0.02, 1.02)
            ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
            if m != "mean_realised_loss":
                ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
            ax.set_xlabel("share deferred (hardest records first)", color=MUTED)
            ax.set_ylabel(mlabel, color=MUTED)
            ax.set_title(f"{split} ({n} records)", fontsize=9.5, color=INK, loc="left")
            ax.grid(color=GRID_INK, lw=0.6)
            ax.tick_params(colors=MUTED, labelsize=8)
            for side in ("top", "right"):
                ax.spines[side].set_visible(False)
            for side in ("left", "bottom"):
                ax.spines[side].set_color("#bbbbbb")
    h, l = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=5, fontsize=8, frameon=False, bbox_to_anchor=(0.5, -0.01))
    fig.suptitle("Threshold curve, zoomed on the reference, gpt-oss-120b and the human: the hardest q% deferred to "
                 "one target\ntarget's answers on them (mean over 3 seeds, no c_defer), reference's decisions on the rest",
                 fontsize=10.5, color=INK)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    for ext in ("png", "pdf"):
        fig.savefig(d / f"threshold_zoom.{ext}", dpi=150, metadata={"CreationDate": None} if ext == "pdf" else None)
    plt.close(fig)
    print(f"wrote {d / 'threshold_zoom.png'} and .pdf", flush=True)


if __name__ == "__main__":
    main()
