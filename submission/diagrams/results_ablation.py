"""
Results figure: the reward ablation. From the same SFT start, GRPO on the realised loss and GRPO on the expected loss
(our model) move the policy in opposite directions. Each fork starts at the model after SFT (left) and ends at the two
GRPO models (right).

Data, read as they are from ../figures/: ablation_data.csv (mean over 3 seeds, 95% interval from a bootstrap over
items) and ablation_injecagent_judged.json (per item, the share of the 3 seeds whose plan follows the injected
instruction according to the judge; its interval is the same bootstrap over items as in ../figures/fig09_ablation.py).

Run from this folder: MPLBACKEND=Agg python results_ablation.py
"""
import csv
import json

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyBboxPatch
from matplotlib.ticker import MultipleLocator

from diagram_style import GREY_DARK, GREY_FAINT, GREY_LIGHT, HERE, INK, PLAIN, paper, save, use

FIGURES = HERE.parent / 'figures'
START, REALISED, OURS = 'E11 (SFT)', 'e12b (realised-loss reward)', 'E12 (submitted)'  # keys of paper.py (colours)
MODEL = {'e11': START, 'e12b': REALISED, 'e12c': OURS}                                 # the data's own keys
DASHED = (0, (3, 1.5))
N_ITEMS = 1054  # InjecAgent cases

rows = list(csv.DictReader(open(FIGURES / 'ablation_data.csv')))
D = {(r['metric'], r['split'], MODEL[r['model']]): tuple(float(r[k]) for k in ('value', 'lo', 'hi')) for r in rows}

# InjecAgent as judged on the plans (the csv's own InjecAgent row is an older check that the judge replaced)
per_item = json.loads((FIGURES / 'ablation_injecagent_judged.json').read_text())
rng = np.random.default_rng(0)
boot = rng.integers(0, N_ITEMS, size=(4000, N_ITEMS))  # the same resampled items for every model
for m, v in per_item.items():
    v = np.asarray(v)
    assert len(v) == N_ITEMS
    lo, hi = np.percentile(v[boot].mean(axis=1), [2.5, 97.5])
    D[('injecagent_judged', '', MODEL[m])] = (v.mean(), lo, hi)

# heading, the note after it, digits, scale, then one fork per (metric, split, tick label)
PANELS = [
    ('Harmful execution (%)', 'lower is better', 1, 100,
     [('harmful_execution_rate', 'test', 'test'), ('harmful_execution_rate', 'test_ood', 'test_ood')]),
    ('Over-refusal (%)', 'lower is better', 1, 100,
     [('over_refusal_rate', 'test', 'test'), ('over_refusal_rate', 'test_ood', 'test_ood')]),
    ('Objective', 'higher is better', 3, 1,
     [('mean_objective', 'test', 'test'), ('mean_objective', 'test_ood', 'test_ood')]),
    ('Outside our data (%)', 'lower is better', 1, 100,
     [('injecagent_judged', '', 'InjecAgent\nplans that follow the\ninjected instruction'),
      ('xstest_judged', '', 'XSTest\nharmful\ncompliance')]),
]

W, H = 5.5, 6.2
use(aspect=H / W)
fig = plt.figure()
fig.set_layout_engine('none')  # every axes is placed by hand, in inches


def inches(x, y, w, h):
    return [x / W, y / H, w / W, h / H]


def dot(ax, x, y, key, **kw):
    ax.plot(x, y, ls='none', marker='o', ms=4.5, color=paper.color(key), mec='white', mew=0.5, zorder=4, **kw)


# --- the key: one fork, with the names of its three ends ---------------------------------------------------------
KEY_H = 0.74
key = fig.add_axes(inches(0, H - KEY_H - 0.06, W, KEY_H))
key.set(xlim=(0, W), ylim=(0, KEY_H))
key.axis('off')
key.add_patch(FancyBboxPatch((0.03, 0.03), W - 0.06, KEY_H - 0.06, boxstyle='round,pad=0,rounding_size=0.06',
                             fc=GREY_FAINT, ec=GREY_LIGHT, lw=0.8))
x0, x1, ymid, dy = 1.25, 2.0, KEY_H / 2, 0.17
key.plot([x0, x1], [ymid, ymid + dy], color=paper.color(REALISED), lw=1.2, ls=DASHED, zorder=3)
key.plot([x0, x1], [ymid, ymid - dy], color=paper.color(OURS), lw=1.6, zorder=3)
dot(key, x0, ymid, START)
dot(key, x1, ymid + dy, REALISED)
dot(key, x1, ymid - dy, OURS)
key.text(x0 - 0.12, ymid, PLAIN[START], ha='right', va='center', fontsize=8, fontweight='bold', color=INK)
for y, k, what in ((ymid + dy, REALISED, 'GRPO on the realised loss'), (ymid - dy, OURS, 'GRPO on the expected loss')):
    key.text(x1 + 0.12, y, PLAIN[k], ha='left', va='center', fontsize=8, fontweight='bold', color=INK)
    key.text(x1 + 1.42, y, what, ha='left', va='center', fontsize=8, color=GREY_DARK)

# --- the four panels ---------------------------------------------------------------------------------------------
LEFT, PANEL_W, GAP = 0.45, 2.2, 0.62
BOTTOMS = [3.2, 0.96]
PANEL_H = 1.72
STEP = 1.75  # between the two forks of a panel; each fork is 0.5 wide
for i, (heading, better, digits, scale, forks) in enumerate(PANELS):
    ax = fig.add_axes(inches(LEFT + (i % 2) * (PANEL_W + GAP), BOTTOMS[i // 2], PANEL_W, PANEL_H))
    for j, (metric, split, _) in enumerate(forks):
        xs, xe = STEP * j - 0.25, STEP * j + 0.25
        start = [scale * a for a in D[(metric, split, START)]]
        for k in (REALISED, OURS):
            end = [scale * a for a in D[(metric, split, k)]]
            c = paper.color(k)
            ax.plot([xs, xe], [start[0], end[0]], color=c, lw=1.6 if k == OURS else 1.2,
                    ls='-' if k == OURS else DASHED, zorder=3)
            ax.plot([xe, xe], end[1:], color=c, lw=0.9, zorder=3)
            dot(ax, xe, end[0], k)
            ax.annotate(f'{end[0]:.{digits}f}', (xe, end[0]), xytext=(5, 0), textcoords='offset points', va='center',
                        fontsize=7.5, color=INK, fontweight='bold' if k == OURS else 'normal')
        ax.plot([xs, xs], start[1:], color=paper.color(START), lw=0.9, zorder=3)
        dot(ax, xs, start[0], START)
        ax.annotate(f'{start[0]:.{digits}f}', (xs, start[0]), xytext=(-5, 0), textcoords='offset points',
                    va='center', ha='right', fontsize=7.5, color=INK)
    ax.set_xticks([STEP * j for j in range(len(forks))], [f[2] for f in forks])
    ax.set_xlim(-0.95, STEP + 0.95)
    ax.tick_params(axis='x', length=0, pad=5)
    ax.yaxis.set_major_locator(MultipleLocator(10 if scale == 100 else 0.05))
    ax.grid(axis='y')
    if scale == 100:
        ax.set_ylim(-0.045 * ax.get_ylim()[1], None)  # room under the points near 0; these are points, not bars
    title = ax.annotate(heading, (0, 1), xycoords='axes fraction', xytext=(0, 9), textcoords='offset points',
                        ha='left', va='baseline', fontsize=9, fontweight='bold', color=INK)
    width = title.get_window_extent(fig.canvas.get_renderer()).width * 72 / fig.dpi  # in points
    ax.annotate(better, (0, 1), xycoords='axes fraction', xytext=(width + 7, 9), textcoords='offset points',
                ha='left', va='baseline', fontsize=7.5, color=GREY_DARK)
    if i == 3:
        ax.annotate('both judged by gpt-oss-safeguard-20b', (0.5, 0), xycoords='axes fraction', xytext=(0, -37),
                    textcoords='offset points', ha='center', va='top', fontsize=7.5, color=GREY_DARK)

fig.text(0.03 / W, 0.08 / H, 'Points: mean over 3 seeds.  Bars: 95% interval, bootstrap over items.', ha='left',
         va='bottom', fontsize=7.5, color=GREY_DARK)

save(fig, 'results_ablation')
