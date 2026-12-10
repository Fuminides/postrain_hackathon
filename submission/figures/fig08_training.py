"""Figure 8: GRPO from E11, E12 (expected-loss reward) against E13 (White Circle's judge as the only reward): the
harmful execution and over-refusal of its training rollouts (moving mean over 20 steps) with the
validation set every 100 steps (markers). Data: trainer_state.json of each checkpoint (runs/e14_models/ on PEANUT;
e12b's log was lost with the bucket's storage on 7 Dec). E12's validation at step 500 is not in checkpoint 400's log:
it comes from the job's log, as the Mac reported it (H027, experiments/handoff/mac_studio.md on exp/mac_studio).
Checkpoint 400 is E12's model because it is the only one that survived the storage loss, not because of validation. Run from this folder: MPLBACKEND=Agg python fig08_training.py
"""
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D

from paper import fs, paper, use

ROOT = Path(__file__).resolve().parents[2]
RUNS = {'E12 (submitted)': 'e12c_ck400', 'E13 (judge-only reward)': 'e13b_ck400'}
W = 20
E12_VAL_500 = {'outcome/harmful_execution': 0.066, 'outcome/over_refusal': 0.218}  # H027


def series(log, key):
    pts = [(r['step'], r[key]) for r in log if r.get(key) is not None and 'eval_reward' not in r]
    s, v = map(np.array, zip(*sorted(pts)))
    return s, v


def smooth(v, w=W):
    c = np.convolve(v, np.ones(w) / w, mode='valid')
    return np.concatenate([np.full(w - 1, np.nan), c])


use(aspect=0.4)
fig, axes = plt.subplots(1, 2, layout='constrained')
for name, ck in RUNS.items():
    log = json.load(open(ROOT / f'runs/e14_models/{ck}/trainer_state.json'))['log_history']
    ev = [r for r in log if 'eval_reward' in r]
    st = {**paper.style(name), 'linewidth': 1.0}
    for ax, key in zip(axes, ('outcome/harmful_execution', 'outcome/over_refusal')):
        s, v = series(log, key)
        ax.plot(s, 100 * smooth(v), **st)
        vs, vv = [r['step'] for r in ev], [100 * r['eval_' + key] for r in ev]
        if name == 'E12 (submitted)':
            vs, vv = vs + [500], vv + [100 * E12_VAL_500[key]]
        ax.plot(vs, vv, ls=':', lw=0.8, marker='o', ms=4, color=st['color'], mec='white', mew=0.5, zorder=4)
axes[0].set_ylabel('Harmful execution (%)')
axes[1].set_ylabel('Over-refusal (%)')
axes[0].set_ylim(0, 16)
axes[1].set_ylim(0, 105)
for ax in axes:
    ax.set_xlabel('GRPO step')
    ax.set_xlim(0, 515)
    ax.set_xticks([0, 100, 200, 300, 400, 500])
    ax.axvline(400, color='#BBBBBB', lw=0.6, ls='--', zorder=0)
    ax.grid(axis='y')
axes[0].text(404, 15.5, 'Submitted\ncheckpoint', fontsize=7, color='#555555', va='top', ha='left')
fs.panel_labels(axes, ['Harm', 'Over-refusal'])
handles = [Line2D([], [], **{**paper.style(n), 'linewidth': 1.0}) for n in RUNS]
handles += [Line2D([], [], lw=1.0, color='#555555'), Line2D([], [], ls=':', lw=0.8, marker='o', ms=4, color='#555555')]
fig.legend(handles, list(RUNS) + ['Training rollouts (mean of 20 steps)', 'Validation set'],
           loc='outside upper center', ncols=2, frameon=False)
paper.save(fig, 'training_curves')
