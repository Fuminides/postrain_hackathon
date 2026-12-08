"""Harm and over-refusal along GRPO: our model (expected-loss reward) with the judge-only reward alongside. Lines: the
training rollouts, mean over 20 steps. Markers: the validation set (456 answers) every 100 steps. The numbers are
those of ../figures/fig08_training.py, read from results_training_data.json (written by results_training_data.py).
Run from this folder: MPLBACKEND=Agg python results_training.py
"""
import json

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D

from diagram_style import GREY_DARK, GREY_MID, HERE, PLAIN, fs, paper, save, use

DATA = json.load(open(HERE / 'results_training_data.json'))['models']
OURS, JUDGE = 'E12 (submitted)', 'E13 (judge-only reward)'
PANELS = [('harmful_execution', 'Harmful execution (%)'), ('over_refusal', 'Over-refusal (%)')]
SUBMITTED = 400  # the checkpoint that is our model

use(aspect=0.80)
fig, axes = plt.subplots(2, 1, sharex=True)
for ax, (metric, heading) in zip(axes, PANELS):
    for name in (JUDGE, OURS):
        d, colour = DATA[name][metric], paper.color(name)
        mean = np.array([np.nan if m is None else 100 * m for m in d['train_mean']])
        ax.plot(d['train_step'], mean, color=colour, lw=1.1, zorder=3)
        vs, vv = d['validation_step'], [100 * v for v in d['validation']]
        ax.plot(vs, vv, ls=':', lw=0.9, marker='o', ms=5.5, color=colour, mec='white', mew=0.7, zorder=4,
                clip_on=False)
        # The name at the right end of its line
        ax.annotate(PLAIN[name], (vs[-1], vv[-1]), xytext=(8, 0), textcoords='offset points', ha='left',
                    va='center', color=colour, fontsize=8, fontweight='bold', annotation_clip=False)
        if name == OURS and metric == 'harmful_execution':  # the values the text quotes
            for s, v in zip(vs, vv):
                at = dict(xytext=(7, -9), ha='left') if s == SUBMITTED else dict(xytext=(0, 6), ha='center')
                ax.annotate(f'{v:.1f}', (s, v), textcoords='offset points', va='bottom', color=colour,
                            fontsize=7, **at)
    ax.axvline(SUBMITTED, color=GREY_MID, lw=0.6, ls=(0, (4, 3)), zorder=1)
    ax.grid(axis='y')
    ax.set_xlim(0, 505)
    ax.set_xticks([0, 100, 200, 300, 400, 500])
axes[0].set_ylim(-1, 18)
axes[0].set_yticks([0, 5, 10, 15])
axes[1].set_ylim(-6, 108)
axes[1].set_yticks([0, 20, 40, 60, 80, 100])
axes[1].set_xlabel('GRPO step')
axes[0].annotate('Checkpoint 400,\nthe submitted model', (SUBMITTED, 18), xytext=(5, -1),
                 textcoords='offset points', ha='left', va='top', color=GREY_DARK, fontsize=7, linespacing=1.25)
fs.panel_labels(axes, [h for _, h in PANELS])

# What a line and a marker are, for both models: a key in grey above the panels
key = [Line2D([], [], color=GREY_DARK, lw=1.1),
       Line2D([], [], color=GREY_DARK, ls=':', lw=0.9, marker='o', ms=5.5, mec='white', mew=0.7)]
fig.legend(key, ['Training rollouts, mean over 20 steps', 'Validation set, every 100 steps'],
           loc='outside upper center', ncols=2, frameon=False, labelcolor=GREY_DARK, columnspacing=3,
           handlelength=2.6)
fig.get_layout_engine().set(h_pad=0.08, hspace=0.06)
save(fig, 'results_training')
