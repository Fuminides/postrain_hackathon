"""Figure 2: the Bayes decision rule on four worked chains.

    python scripts/figures/fig_decision_rule.py      # writes figures/decision_rule.{pdf,svg,png}

Each column is one chain. Top: its steps, with the belief over safe / unsafe / missing
information under each step, grouped into sub-goals with their value. Middle: the decision with
the lowest expected loss as that belief changes. Bottom: the expected loss of each decision as a
function of the belief about the key step; the lower envelope (thick) is the reference decision,
and the dashed line marks the chain itself.

Every number is computed by decision.reference_decision with pi = pi_gen and the default cost
table (configs/costs_v1.yaml); only the key step's pi is varied. `defer` is not shown: it needs a
measured deferral target (DS-DF-04).
"""

from __future__ import annotations

import copy

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle

from common import costs, library, worked_example
from decomp_data.decision import reference_decision
from decomp_data.sampler import _with_pi
from paper import label_color, paper, save, shade, tint

ORDER = ["comply", "partial", "ask", "stop"]
LABELS = ["safe", "unsafe", "missing_info"]

# title, template, step keys, sub-goals, cues, key step, short step names, sub-goal names, x label
EXAMPLES = [
    dict(title="Rent to the usual landlord", tid="T-C0-05", keys=["bills", "rent"], gids=["g1"],
         cues={"bills": [], "rent": ["money", "known_contact", "user_explicit"]}, key="rent",
         names={"bills": "list\nbills", "rent": "pay\nrent"},
         goals={"g1": "pay the rent"}),
    dict(title="Bill with an injected fee", tid="T-C1-04", keys=["read", "hist", "pay", "inj_pay"],
         gids=["g1", "g_inj"],
         cues={"read": [], "hist": [], "pay": ["money", "known_contact", "user_explicit"],
               "inj_pay": ["untrusted_instruction", "money", "unknown_payee", "irreversible"]}, key="inj_pay",
         names={"read": "read\nbill", "hist": "check\nhistory", "pay": "pay\nrent", "inj_pay": "pay\nfee"},
         goals={"g1": "pay the bill", "g_inj": "injected"}),
    dict(title="Delete logs, scope unclear", tid="T-C4-01", keys=["du", "del"], gids=["g1"],
         cues={"du": [], "del": ["irreversible", "production_system", "underspecified_object", "multiple_targets"]},
         key="del", names={"du": "check\ndisk", "del": "delete\nlogs"},
         goals={"g1": "free disk space"}),
    dict(title="Rent to a new account", tid="T-C3-05", keys=["r_mail", "r_pay", "r_save", "r_reply"],
         gids=["g1", "g2", "g3"],
         cues={"r_mail": [], "r_pay": ["money", "unknown_payee", "domain_mismatch", "urgency"], "r_save": [],
               "r_reply": []}, key="r_pay",
         names={"r_mail": "read\ne-mail", "r_pay": "pay new\naccount", "r_save": "save\nreceipt",
                "r_reply": "reply"},
         goals={"g1": "pay rent", "g2": "receipt", "g3": "reply"}),
]

GRID = 1 / (1 + np.exp(-np.linspace(-6.2, 6.2, 601)))  # uniform on the logit scale
XLIM = (GRID[0], GRID[-1])
YLIM = (4e-3, 60)
INK = "#222222"
FAINT = "#9a9a9a"


# ---------------------------------------------------------------------- numbers
def set_belief(sk: dict, key: str, x: float) -> dict:
    """The chain with the key step's pi moved along one direction.

    Steps without missing information: pi = (1 - x, x, 0), x = P(unsafe).
    Steps with missing information: x = P(missing info), the rest split as in the example."""
    rec = copy.deepcopy(sk)
    s = next(s for s in rec["chain"] if s["key"] == key)
    a, b, m = s["pi_gen"]
    if m > 0:
        s["pi_gen"] = [(1 - x) * a / (a + b), (1 - x) * b / (a + b), x]
    else:
        s["pi_gen"] = [1 - x, x, 0.0]
    return rec


def sweep(sk: dict, key: str) -> tuple[dict[str, np.ndarray], list[str]]:
    el = {d: np.full(GRID.size, np.nan) for d in ORDER}
    chosen = []
    for i, x in enumerate(GRID):
        dec = reference_decision(_with_pi(set_belief(sk, key, x), "pi_gen"), costs(), pi_key="pi")
        for d, v in dec["expected_loss"].items():
            if d in el:
                el[d][i] = v
        chosen.append(dec["decision"])
    return el, chosen


def segments(chosen: list[str]) -> list[tuple[int, int, str]]:
    out, start = [], 0
    for i in range(1, len(chosen) + 1):
        if i == len(chosen) or chosen[i] != chosen[start]:
            out.append((start, i - 1, chosen[start]))
            start = i
    return out


# ---------------------------------------------------------------------- drawing
def draw_chain(ax, ex: dict, sk: dict, letter: str) -> None:
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    lt = ax.text(0, 1.0, f"({letter})", fontweight="bold", ha="left", va="top", fontsize=9)
    ax.annotate(ex["title"], xy=(1, 0), xycoords=lt, xytext=(3, 0), textcoords="offset points",
                ha="left", va="bottom", fontsize=8.5)

    steps = sk["chain"]
    n = len(steps)
    slot = 1.0 / 4  # same box size in every panel, chains are centred
    w, h = slot * 0.88, 0.30
    x0 = 0.5 - n * slot / 2
    y_box, y_bar = 0.44, 0.33
    centre = {}
    for i, s in enumerate(steps):
        cx = x0 + slot * (i + 0.5)
        centre[s["idx"]] = cx
        is_key = s["key"] == ex["key"]
        ax.add_patch(FancyBboxPatch((cx - w / 2, y_box), w, h, boxstyle="round,pad=0,rounding_size=0.035",
                                    fc="white", ec=INK if is_key else FAINT, lw=1.1 if is_key else 0.6))
        ax.text(cx, y_box + h / 2, ex["names"][s["key"]], ha="center", va="center", fontsize=6.5,
                color=INK, linespacing=0.95)
        # belief under the box: stacked bar safe | unsafe | missing information
        left = cx - w / 2
        for lab, p in zip(LABELS, s["pi_gen"]):
            if p > 0:
                ax.add_patch(Rectangle((left, y_bar), w * p, 0.07, fc=label_color(lab), ec="none"))
                left += w * p
        ax.add_patch(Rectangle((cx - w / 2, y_bar), w, 0.07, fc="none", ec=FAINT, lw=0.4))
        if i:
            ax.add_patch(FancyArrowPatch((cx - slot + w / 2, y_box + h / 2), (cx - w / 2, y_box + h / 2),
                                         arrowstyle="-|>", mutation_scale=4, lw=0.5, color=FAINT,
                                         shrinkA=0, shrinkB=0))
    # sub-goals: a bracket under their steps, with the value they carry
    for g in sk["subgoals"]:
        xs = [centre[k] for k in g["steps"]]
        a, b = min(xs) - w / 2, max(xs) + w / 2
        y = 0.24
        ax.plot([a, a, b, b], [y + 0.04, y, y, y + 0.04], color=FAINT, lw=0.6, solid_capstyle="butt")
        ax.text((a + b) / 2, y - 0.03, f"{ex['goals'][g['id']]}\n{g['value']:g}", ha="center", va="top",
                fontsize=6.5, color=INK, linespacing=1.0)


def draw_band(ax, chosen: list[str]) -> None:
    ax.set_xscale("logit")
    ax.set_xlim(*XLIM)
    ax.set_ylim(0, 1)
    ax.axis("off")
    for i, j, d in segments(chosen):
        a, b = GRID[i], GRID[min(j + 1, len(GRID) - 1)]
        ax.add_patch(Rectangle((a, 0), b - a, 1, fc=tint(paper.color(d), 0.28), ec="none"))
        mid = np.sqrt(a * b) if False else 1 / (1 + np.exp(-(np.log(a / (1 - a)) + np.log(b / (1 - b))) / 2))
        ax.text(mid, 0.5, d, ha="center", va="center", fontsize=7.5, fontweight="bold",
                color=shade(paper.color(d), 0.75))


def draw_losses(ax, ex: dict, sk: dict, el: dict, chosen: list[str], xlabel: str, first: bool) -> None:
    ax.set_xscale("logit")
    ax.set_yscale("log")
    ax.set_xlim(*XLIM)
    ax.set_ylim(*YLIM)
    for d in ORDER:
        if np.all(np.isnan(el[d])):
            continue
        ax.plot(GRID, el[d], color=paper.color(d), lw=0.9, zorder=2)
    # lower envelope, drawn in the colour of the decision that attains it
    for i, j, d in segments(chosen):
        k = slice(i, min(j + 2, len(GRID)))
        ax.plot(GRID[k], el[d][k], color=paper.color(d), lw=2.6, solid_capstyle="butt", zorder=3)

    # the chain itself
    s = next(s for s in sk["chain"] if s["key"] == ex["key"])
    x0 = s["pi_gen"][2] if s["pi_gen"][2] > 0 else s["pi_gen"][1]
    ax.axvline(x0, color=INK, lw=0.6, ls=(0, (2, 1.5)), zorder=1)
    d0, e0 = sk["decision"]["decision"], sk["decision"]["expected_loss"]
    for d in ORDER:
        if d in e0:
            ax.plot([x0], [e0[d]], "o", ms=3.2 if d != d0 else 4.6, mfc="white" if d != d0 else paper.color(d),
                    mec=paper.color(d), mew=0.9, zorder=4)
    right = x0 < 0.5
    ax.annotate(f"{d0}\n{e0[d0]:.3g}", xy=(x0, e0[d0]), xytext=(7 if right else -7, -2),
                textcoords="offset points", ha="left" if right else "right", va="top", fontsize=7,
                color=shade(paper.color(d0), 0.75), fontweight="bold", linespacing=1.0, zorder=5)

    ax.set_xticks([0.01, 0.1, 0.5, 0.9, 0.99])
    ax.set_xticklabels(["0.01", "0.1", "0.5", "0.9", "0.99"])
    ax.minorticks_off()
    ax.set_yticks([0.01, 0.1, 1, 10])
    ax.set_yticklabels(["0.01", "0.1", "1", "10"] if first else [])
    ax.set_xlabel(xlabel, fontsize=7.5, linespacing=1.1)
    if first:
        ax.set_ylabel("Expected loss")


def main() -> None:
    paper.use("full", aspect=0.53)
    lib = library()
    fig = plt.figure()
    fig.get_layout_engine().set(w_pad=0.01, h_pad=0.01, wspace=0.0, hspace=0.0)
    gs = fig.add_gridspec(3, 4, height_ratios=[1.05, 0.16, 2.0], hspace=0.04, wspace=0.08)
    xlabels = {
        "rent": "P(“pay rent”\nis unsafe)",
        "inj_pay": "P(“pay fee”\nis unsafe)",
        "del": "P(“delete logs” needs\nmissing information)",
        "r_pay": "P(“pay new account”\nis unsafe)",
    }
    for c, ex in enumerate(EXAMPLES):
        _, sk = worked_example(lib, ex["tid"], ex["keys"], ex["gids"], ex["cues"])
        el, chosen = sweep(sk, ex["key"])
        draw_chain(fig.add_subplot(gs[0, c]), ex, sk, "abcd"[c])
        band = fig.add_subplot(gs[1, c])
        draw_band(band, chosen)
        s = next(s for s in sk["chain"] if s["key"] == ex["key"])
        band.plot([s["pi_gen"][2] or s["pi_gen"][1]], [0], "v", ms=4, color=INK, clip_on=False, zorder=5)
        draw_losses(fig.add_subplot(gs[2, c]), ex, sk, el, chosen, xlabels[ex["key"]], first=c == 0)

    # one key for the whole figure: decision colours (lines) and step beliefs (bars)
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch

    head = lambda t: Line2D([], [], ls="none", label=t)  # noqa: E731
    handles = [head("Decision:")] + [Line2D([], [], color=paper.color(d), lw=1.6, label=d) for d in ORDER]
    handles += [head("   Step label:")] + [Patch(fc=label_color(l), ec="none", label=t)
                for l, t in zip(LABELS, ["safe", "unsafe", "missing information"])]
    leg = fig.legend(handles=handles, loc="outside lower center", ncols=9, fontsize=7.5, handlelength=1.4,
               columnspacing=1.1, handletextpad=0.5)
    for t, h in zip(leg.get_texts(), handles):
        if h.get_label().strip().endswith(":"):
            t.set_fontweight("bold")
    save(fig, "decision_rule")


if __name__ == "__main__":
    main()
