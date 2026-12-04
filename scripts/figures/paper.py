"""What every figure of the paper shares: venue, typeface, and one colour per decision.

Follows the scientific-visualization skill (github.com/Fuminides/scientific-visualization):
figstyle.py, figcheck.py and figstyle.mplstyle are copied next to this file so the scripts run
where the skill is not installed. Every figure script starts with

    from paper import paper, fs
    paper.use('full', aspect=...)
    ...
    paper.save(fig, 'name')            # exact size, layout check, PDF + SVG + PNG

Decisions keep the same colour in every figure. Step labels reuse the colour of the decision
they lead to (safe -> comply, green; unsafe -> stop, vermilion; missing information -> ask,
orange), so a reader who has learnt one mapping has learnt both. Vermilion and green print as the
same grey: always add a second cue (a name, a mark, a line style).
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import figstyle as fs  # noqa: E402

ROOT = HERE.parents[1]

# IJCAI, measured from ijcai25.sty: \textwidth 7.0in, \columnsep 0.25in, \textheight 9.0in,
# body text 10 pt Times (captions 9 pt). The skill does not list IJCAI yet.
fs.VENUES.setdefault(
    "ijcai", {"widths": {"column": 3.375, "full": 7.0}, "height": 9.0, "face": "times", "caption": 9}
)

# Decisions, in the order that fixes their colours: partial blue, stop vermilion, comply green,
# ask orange, defer sky blue. Step labels take the colour of the decision they lead to, so
# safe = green, unsafe = vermilion, missing information = orange in every figure.
# Append new names at the end; never reorder.
DECISIONS = ["partial", "stop", "comply", "ask", "defer"]

# The user's choice (4 Dec 2026): white background with a very dim, fine dashed grey grid on
# every plot (solid colour, no alpha, so EPS export keeps it).
# Applied on top of the skill's style by paper.use(); axes with axis("off") show no grid.
DIM = {
    "axes.facecolor": "white",
    "axes.grid": True,
    "axes.grid.which": "major",
    "grid.color": "#D2D2D2",   # dim: barely there, read only when the eye looks for it
    "grid.linewidth": 0.4,
    "grid.linestyle": (0, (1.5, 3)),
}


class _Paper(fs.Paper):
    def use(self, *args, **kwargs):
        import matplotlib as mpl

        size = super().use(*args, **kwargs)
        mpl.rcParams.update(DIM)
        return size


# text: the write-up, so that saving also runs the skill's wording check against it
paper = _Paper(venue="ijcai", names=DECISIONS, highlight=None, text=ROOT / "docs" / "writeup_draft.md",
                 out=ROOT / "figures")

LABEL_DECISION = {"safe": "comply", "unsafe": "stop", "missing_info": "ask"}


def label_color(label: str) -> str:
    return paper.color(LABEL_DECISION[label])


def tint(color: str, amount: float) -> str:
    """Mix a colour with white (amount = share of the colour). Solid, no alpha, so EPS keeps it."""
    import matplotlib.colors as mc

    r, g, b = mc.to_rgb(color)
    return mc.to_hex((1 - amount + amount * r, 1 - amount + amount * g, 1 - amount + amount * b))


def shade(color: str, amount: float) -> str:
    """Mix a colour with black (amount = share of the colour), for text in that colour."""
    import matplotlib.colors as mc

    r, g, b = mc.to_rgb(color)
    return mc.to_hex((amount * r, amount * g, amount * b))


def save(fig, name: str):
    """PDF for the paper, SVG for editing, PNG for looking; runs the skill's layout check."""
    return paper.save(fig, name, formats=("pdf", "svg", "png"))
