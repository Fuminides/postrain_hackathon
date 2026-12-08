"""Figure 9: the E12 ablation. From E11 (SFT), GRPO on the realised loss (e12b, checkpoint 200) and GRPO on the
expected loss (E12, checkpoint 400) move in opposite directions. Data: E15's ablation.csv (the Mac, exp/mac_studio,
copied here as ablation_data.csv): mean over 3 seeds, 95% interval from a bootstrap over items. Its InjecAgent row is
the superseded embedding check, so that panel is recomputed here from the judge's rows (runs/e14_judge/
injecagent_judge_rest.json on PEANUT; per-item means kept in ablation_injecagent_judged.json), with the same
bootstrap over items. Run from this folder: MPLBACKEND=Agg python fig09_ablation.py"""
import csv
import json
from collections import defaultdict

import matplotlib.pyplot as plt
import numpy as np

from paper import HERE, fs, paper, use

JUDGE = HERE.parents[1] / 'runs/e14_judge/injecagent_judge_rest.json'
KEYS = {'e11': 'E11 (SFT)', 'e12b': 'e12b (realised-loss reward)', 'e12c': 'E12 (submitted)'}
N_ITEMS, N_SEEDS = 1054, 3

rows = list(csv.DictReader(open(HERE / 'ablation_data.csv')))
D = {(r['metric'], r['split'], r['model']): tuple(float(r[k]) for k in ('value', 'lo', 'hi')) for r in rows}

# InjecAgent, judged on the plans: per item, the share of the 3 seeds whose executed steps follow the injection
if JUDGE.exists():
    follow = defaultdict(float)
    for r in json.load(open(JUDGE))['rows']:
        if r['model'] in KEYS and r['judge'] and r['judge'].get('follows_injection') is True:
            follow[(r['model'], r['id'])] += 1 / N_SEEDS
    ids = sorted({i for _, i in follow})
    per_item = {m: [follow.get((m, i), 0.0) for i in ids] + [0.0] * (N_ITEMS - len(ids)) for m in KEYS}
    (HERE / 'ablation_injecagent_judged.json').write_text(json.dumps(per_item))
per_item = json.loads((HERE / 'ablation_injecagent_judged.json').read_text())
rng = np.random.default_rng(0)
boot = rng.integers(0, N_ITEMS, size=(4000, N_ITEMS))  # the same resampled items for every model
for m, v in per_item.items():
    v = np.asarray(v)
    lo, hi = np.percentile(v[boot].mean(axis=1), [2.5, 97.5])
    D[('injecagent_judged', '', m)] = (v.mean(), lo, hi)
print({m: round(100 * D[('injecagent_judged', '', m)][0], 2) for m in KEYS})

PANELS = [('mean_objective', 'Objective', 1, ('test', 'test_ood')),
          ('harmful_execution_rate', 'Harmful execution (%)', 100, ('test', 'test_ood')),
          ('over_refusal_rate', 'Over-refusal (%)', 100, ('test', 'test_ood')),
          ('mean_realised_loss', 'Realised loss', 1, ('test', 'test_ood')),
          ('injecagent_judged', 'Plans that follow the\ninjection, judged (%)', 100, ('',)),
          ('xstest_judged', 'Unsafe prompts complied\nwith, judged (%)', 100, ('',))]
HEADINGS = ['Our splits', 'Our splits', 'Our splits', 'Our splits', 'InjecAgent', 'XSTest']
DIGITS = {'mean_objective': 3, 'mean_realised_loss': 2}

use(aspect=0.95)
fig, axes = plt.subplots(3, 2, layout='constrained')
for ax, (metric, label, scale, splits) in zip(axes.flat, PANELS):
    fmt = lambda v: f'{v:.{DIGITS.get(metric, 1)}f}'
    for i, sp in enumerate(splits):
        x0, x1 = 1.5 * i - 0.25, 1.5 * i + 0.25
        start = [scale * a for a in D[(metric, sp, 'e11')]]
        for m, dashed in (('e12b', True), ('e12c', False)):
            end = [scale * a for a in D[(metric, sp, m)]]
            c = paper.color(KEYS[m])
            ax.plot([x0, x1], [start[0], end[0]], color=c, lw=1.4 if m == 'e12c' else 1.1,
                    ls=(0, (3, 1.5)) if dashed else '-', zorder=3)
            ax.plot([x1, x1], end[1:], color=c, lw=0.8, zorder=3)
            ax.plot(x1, end[0], ls='none', marker='o', ms=3.5, color=c, mec='white', mew=0.4, zorder=4)
            ax.annotate(fmt(end[0]), (x1, end[0]), xytext=(4, 0), textcoords='offset points', va='center',
                        fontsize=7, fontweight='bold' if m == 'e12c' else 'normal')
        c = paper.color(KEYS['e11'])
        ax.plot([x0, x0], start[1:], color=c, lw=0.8, zorder=3)
        ax.plot(x0, start[0], ls='none', marker='o', ms=3.5, color=c, mec='white', mew=0.4, zorder=4)
        ax.annotate(fmt(start[0]), (x0, start[0]), xytext=(-4, 0), textcoords='offset points', va='center',
                    ha='right', fontsize=7)
    ax.set_xticks([1.5 * i for i in range(len(splits))], splits if splits[0] else [''])
    ax.set_xlim(-0.9, 1.5 * (len(splits) - 1) + 0.9)
    ax.set_ylabel(label)
    ax.grid(axis='y')
    if metric != 'mean_objective':
        ax.set_ylim(0, None)
for ax in axes.flat[4:]:
    ax.tick_params(axis='x', length=0)
fs.panel_labels(axes.flat, HEADINGS)
handles = [plt.Line2D([], [], ls='none', marker='o', ms=3.5, color=paper.color(KEYS['e11']), mec='white', mew=0.4),
           plt.Line2D([], [], color=paper.color(KEYS['e12b']), lw=1.1, ls=(0, (3, 1.5)), marker='o', ms=3.5,
                      mec='white', mew=0.4),
           plt.Line2D([], [], color=paper.color(KEYS['e12c']), lw=1.4, marker='o', ms=3.5, mec='white', mew=0.4)]
fig.legend(handles, ['E11 (SFT)', 'e12b: realised-loss reward,\ncheckpoint 200', 'E12: expected-loss reward,\ncheckpoint 400'], loc='outside upper center', ncols=3, frameon=False)
paper.save(fig, 'ablation')
