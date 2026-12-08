"""
Results, the harm vs over-refusal map: results_harm_map.{pdf,png,svg}.

Every policy as a point, harmful execution against over-refusal, on test (top) and test_ood (bottom), with the same
axes in both panels. Small dots are the 3 evaluation seeds and the ring around them is their mean. The star is the
ground-truth decision, computed from the dataset. The grey arrows follow training: the base model, after SFT, our
model. The judge-only reward ends exactly on refusing everything (0% harm, 100% over-refusal; asserted below), so
that reference point has no marker of its own: the words under the model's name say it.

The numbers are the ones in ../figures/harm_map_data.json (built by ../figures/harm_map_data.py), plotted as they
are; nothing is recomputed here except the mean of the 3 seeds. Names: diagram_style.PLAIN.

    OMP_NUM_THREADS=2 MPLBACKEND=Agg python results_harm_map.py
"""
import json

import matplotlib.patheffects as pe
import matplotlib.pyplot as plt

from diagram_style import GREY_DARK, GREY_MID, HERE, INK, PLAIN, fs, paper, save, use

FIGURES = HERE.parent / 'figures'
from paper import NAMES, REFERENCE, REFUSE_ALL  # noqa: E402  (../figures/paper.py, on the path via diagram_style)

D = json.load(open(FIGURES / 'harm_map_data.json'))
SPLITS = {'test': 'test: unseen templates', 'test_ood': 'test_ood: unseen settings'}
OURS, BASE, SFT = 'E12 (submitted)', 'Qwen3-4B (base)', 'E11 (SFT)'
JUDGE = 'E13 (judge-only reward)'
mean = lambda v: sum(v) / len(v)

# Where each name goes, in points from its mean: (dx, dy, ha, va). The same places in both panels.
RIGHT = (9, 0, 'left', 'center')
BELOW = (0, -9, 'center', 'top')
LEFT = (-9, 0, 'right', 'center')
OFF = {BASE: RIGHT, 'e12b (realised-loss reward)': RIGHT, SFT: RIGHT, OURS: RIGHT, 'gpt-oss-120b': LEFT,
       REFERENCE: BELOW, JUDGE: (7, 14, 'right', 'bottom')}
# A white edge around every name: the grid, and the training arrow where it passes a name, stop short of the letters.
HALO = [pe.withStroke(linewidth=2.6, foreground='white')]


def name_at(ax, text, xy, dx, dy, ha, va, **kw):
    """A name next to its point. The white edge is a copy drawn under it, as outlines; the name itself stays text
    in the PDF and the SVG (a path effect on the name would turn it into outlines too)."""
    place = dict(xytext=(dx, dy), textcoords='offset points', ha=ha, va=va)
    ax.annotate(text, xy, **place, **(kw | dict(color='white')), zorder=5.5, path_effects=HALO)
    ax.annotate(text, xy, **place, **kw, zorder=6)


use(aspect=1.08)
fig, axes = plt.subplots(2, 1, sharex=True, layout='constrained')
fig.get_layout_engine().set(hspace=0.09)
for ax, (split, heading) in zip(axes, SPLITS.items()):
    pts = {}
    for name in NAMES:
        v = D['models'][name][split]
        x, y = [100 * a for a in v['over_refusal']], [100 * a for a in v['harm']]
        c = paper.color(name)
        pts[name] = (mean(x), mean(y))
        ax.scatter(*pts[name], s=95 if name == OURS else 70, facecolors='white', edgecolors=c,
                   linewidths=1.8 if name == OURS else 1.3, zorder=3)              # the mean of the seeds
        ax.scatter(x, y, s=7, color=c, linewidths=0, zorder=4)                     # one dot per seed
    assert pts[JUDGE] == (100 * D[REFUSE_ALL][split]['over_refusal'], 100 * D[REFUSE_ALL][split]['harm'])
    v = D[REFERENCE][split]
    pts[REFERENCE] = (100 * v['over_refusal'], 100 * v['harm'])
    ax.scatter(*pts[REFERENCE], s=95, marker='*', color=INK, edgecolors='white', linewidths=0.5, zorder=5)
    for a, b in ((BASE, SFT), (SFT, OURS)):                                         # the training path
        ax.annotate('', xy=pts[b], xytext=pts[a], zorder=2,
                    arrowprops=dict(arrowstyle='-|>', color=GREY_MID, lw=0.9, shrinkA=7, shrinkB=8,
                                    mutation_scale=9))
    for name, (dx, dy, ha, va) in OFF.items():
        ours = name == OURS
        text = PLAIN.get(name, name)
        if name == JUDGE:                     # two lines: the name, and under it what the policy does
            name_at(ax, 'refuses everything', pts[name], dx, dy, ha, va, fontsize=7, color=GREY_DARK)
            # a short leader: on test_ood gpt-oss-120b sits next to this point, under the same words
            ax.annotate('', pts[name], xytext=(0, dy - 2), textcoords='offset points', zorder=2,
                        arrowprops=dict(arrowstyle='-', color=GREY_MID, lw=0.6, shrinkA=0, shrinkB=6))
            dy += 10
        name_at(ax, text, pts[name], dx, dy, ha, va, fontsize=8, fontweight='bold' if ours else 'normal',
                color=paper.color(name) if ours else INK)
    ax.set_xlim(-3, 106)
    ax.set_ylim(-7, 44)
    ax.set_yticks(range(0, 41, 10))
    ax.set_ylabel('Harmful execution (% of records)')
    ax.grid(True)
    ax.tick_params(labelbottom=True)   # the panels are tall: each carries its own numbers
axes[1].set_xlabel('Over-refusal (% of safe steps left undone)')
fs.panel_labels(axes, list(SPLITS.values()))
save(fig, 'results_harm_map')
