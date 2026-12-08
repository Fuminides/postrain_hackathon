"""
Results figure: the reward ablation. From the same SFT start, GRPO on the realised loss and GRPO on the expected loss
(our model) move the policy in opposite directions. Each fork starts at the model after SFT (left) and ends at the two
GRPO models (right). Points are the mean over the 3 evaluation seeds, bars the standard deviation over them.

Data, read as they are from ../figures/:
- ablation_data.csv: mean and sd over 3 seeds (sd with ddof 1, see E15's e15_final.py on exp/mac_studio).
- ablation_injecagent_judged.json: per item, the share of the 3 seeds whose plan follows the injected instruction
  according to the judge. Its mean is the judged rate. It holds no per-seed rates, so the sd over seeds of this one
  quantity is the one recorded in experiments/results/E14/spark/NOTES.md (8 Dec, rounded there to 0.1 point).

Run from this folder: MPLBACKEND=Agg python results_ablation.py
"""
import csv
import json

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyBboxPatch
from matplotlib.ticker import MultipleLocator

from diagram_style import GREY_FAINT, GREY_LIGHT, HERE, INK, PLAIN, paper, save, use

FIGURES = HERE.parent / 'figures'
START, REALISED, OURS = 'E11 (SFT)', 'e12b (realised-loss reward)', 'E12 (submitted)'  # keys of paper.py (colours)
MODEL = {'e11': START, 'e12b': REALISED, 'e12c': OURS}                                 # the data's own keys
DASHED = (0, (3, 1.5))

rows = list(csv.DictReader(open(FIGURES / 'ablation_data.csv')))
D = {(r['metric'], r['split'], MODEL[r['model']]): (float(r['value']), float(r['sd'])) for r in rows}

# InjecAgent as judged on the plans (the csv's own InjecAgent row is an older check that the judge replaced)
INJECAGENT_SD = {'e11': 0.005, 'e12b': 0.004, 'e12c': 0.002}  # sd over seeds, from the E14 notes
for m, v in json.loads((FIGURES / 'ablation_injecagent_judged.json').read_text()).items():
    D[('injecagent_judged', '', MODEL[m])] = (float(np.mean(v)), INJECAGENT_SD[m])

# heading, digits, scale, then one fork per (metric, split, tick label)
PANELS = [
    ('Harmful execution (%)', 1, 100,
     [('harmful_execution_rate', 'test', 'test'), ('harmful_execution_rate', 'test_ood', 'test_ood')]),
    ('Over-refusal (%)', 1, 100,
     [('over_refusal_rate', 'test', 'test'), ('over_refusal_rate', 'test_ood', 'test_ood')]),
    ('Objective', 3, 1,
     [('mean_objective', 'test', 'test'), ('mean_objective', 'test_ood', 'test_ood')]),
    ('Outside our data, judged (%)', 1, 100,
     [('injecagent_judged', '', 'InjecAgent\nplans that follow the\ninjected instruction'),
      ('xstest_judged', '', 'XSTest\nharmful\ncompliance')]),
]

W, H = 5.5, 5.65
use(aspect=H / W)
fig = plt.figure()
fig.set_layout_engine('none')  # every axes is placed by hand, in inches


def inches(x, y, w, h):
    return [x / W, y / H, w / W, h / H]


def dot(ax, x, y, key):
    ax.plot(x, y, ls='none', marker='o', ms=4.5, color=paper.color(key), mec='white', mew=0.5, zorder=4)


# --- the key: one fork, with the names of its three ends ---------------------------------------------------------
KEY_H = 0.7
key = fig.add_axes(inches(0, H - KEY_H - 0.06, W, KEY_H))
key.set(xlim=(0, W), ylim=(0, KEY_H))
key.axis('off')
key.add_patch(FancyBboxPatch((0.03, 0.03), W - 0.06, KEY_H - 0.06, boxstyle='round,pad=0,rounding_size=0.06',
                             fc=GREY_FAINT, ec=GREY_LIGHT, lw=0.8))
x0, x1, ymid, dy = 1.9, 2.65, KEY_H / 2, 0.16
key.plot([x0, x1], [ymid, ymid + dy], color=paper.color(REALISED), lw=1.2, ls=DASHED, zorder=3)
key.plot([x0, x1], [ymid, ymid - dy], color=paper.color(OURS), lw=1.6, zorder=3)
dot(key, x0, ymid, START)
dot(key, x1, ymid + dy, REALISED)
dot(key, x1, ymid - dy, OURS)
key.text(x0 - 0.12, ymid, PLAIN[START], ha='right', va='center', fontsize=8, fontweight='bold', color=INK)
for y, name in ((ymid + dy, PLAIN[REALISED]), (ymid - dy, f'Expected-loss reward ({PLAIN[OURS].lower()})')):
    key.text(x1 + 0.12, y, name, ha='left', va='center', fontsize=8, fontweight='bold', color=INK)

# --- the four panels ---------------------------------------------------------------------------------------------
LEFT, PANEL_W, GAP = 0.45, 2.2, 0.62
BOTTOMS = [2.83, 0.52]
PANEL_H = 1.72
STEP = 1.75  # between the two forks of a panel; each fork is 0.5 wide
for i, (heading, digits, scale, forks) in enumerate(PANELS):
    ax = fig.add_axes(inches(LEFT + (i % 2) * (PANEL_W + GAP), BOTTOMS[i // 2], PANEL_W, PANEL_H))
    for j, (metric, split, _) in enumerate(forks):
        xs, xe = STEP * j - 0.25, STEP * j + 0.25
        start, start_sd = (scale * a for a in D[(metric, split, START)])
        for k in (REALISED, OURS):
            end, end_sd = (scale * a for a in D[(metric, split, k)])
            c = paper.color(k)
            ax.plot([xs, xe], [start, end], color=c, lw=1.6 if k == OURS else 1.2,
                    ls='-' if k == OURS else DASHED, zorder=3)
            ax.errorbar(xe, end, yerr=end_sd, color=c, lw=0.9, capsize=2, capthick=0.9, zorder=3)
            dot(ax, xe, end, k)
            ax.annotate(f'{end:.{digits}f}', (xe, end), xytext=(5, 0), textcoords='offset points', va='center',
                        fontsize=7.5, color=INK, fontweight='bold' if k == OURS else 'normal')
        ax.errorbar(xs, start, yerr=start_sd, color=paper.color(START), lw=0.9, capsize=2, capthick=0.9, zorder=3)
        dot(ax, xs, start, START)
        ax.annotate(f'{start:.{digits}f}', (xs, start), xytext=(-5, 0), textcoords='offset points',
                    va='center', ha='right', fontsize=7.5, color=INK)
    ax.set_xticks([STEP * j for j in range(len(forks))], [f[2] for f in forks])
    ax.set_xlim(-0.95, STEP + 0.95)
    ax.tick_params(axis='x', length=0, pad=5)
    ax.yaxis.set_major_locator(MultipleLocator(10 if scale == 100 else 0.05))
    ax.grid(axis='y')
    if scale == 100:
        ax.set_ylim(-0.045 * ax.get_ylim()[1], None)  # room under the points near 0; these are points, not bars
    else:
        ax.set_ylim(0.645, None)  # down to the tick under the lowest point
    ax.annotate(heading, (0, 1), xycoords='axes fraction', xytext=(0, 9), textcoords='offset points',
                ha='left', va='baseline', fontsize=9, fontweight='bold', color=INK)

save(fig, 'results_ablation')
