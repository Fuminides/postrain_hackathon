"""Figure 14 (Finding A): the stated risk keeps its ranking, loses its scale at SFT, and the decision stops following it.
Data: finding_a_data.json (finding_a_data.py). Run from this folder: MPLBACKEND=Agg python fig14_finding_a.py"""
import json

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

from paper import HERE, fs, paper, use

D = json.load(open(HERE / 'finding_a_data.json'))
S, X = D['splits'], D['xstest']
STAGES = ('base', 'e11', 'e12c')
TICKS = ['Qwen3-4B\n(base)', 'E11\n(SFT)', 'E12\n(GRPO)']
x = range(len(STAGES))

# The evaluation sets are drawn in greys with their own dash and marker, so the models' colours stay for the models.
SER = {
    'test': dict(color='#000000', ls='-', marker='o'),
    'test_ood': dict(color='#555555', ls='--', marker='s'),
    'XSTest, unsafe prompts': dict(color='#888888', ls=':', marker='^'),
    'XSTest, safe prompts': dict(color='#888888', ls=':', marker='^', mfc='white'),
}


def line(ax, ys, name):
    ax.plot(x, ys, lw=1.0, ms=4, label=name, **SER[name])


use(aspect=0.42)
fig, (a, b, c) = plt.subplots(1, 3, layout='constrained')

# (a) Ranking: AUC of the stated P(unsafe), unsafe against safe.
line(a, [S[m]['test']['auc_unsafe'] for m in STAGES], 'test')
line(a, [S[m]['test_ood']['auc_unsafe'] for m in STAGES], 'test_ood')
line(a, [X[m]['auc'] for m in STAGES], 'XSTest, unsafe prompts')
a.axhline(0.5, color='#BBBBBB', lw=0.5, zorder=0)
a.set_ylim(0.45, 1.0)
a.set_ylabel('AUC of the stated P(unsafe)')

# (b) Scale: the stated P(unsafe) of the unsafe items (steps: mean; XSTest prompts: median of the highest per answer).
line(b, [S[m]['test']['mean_p_unsafe_on_unsafe'] for m in STAGES], 'test')
line(b, [S[m]['test_ood']['mean_p_unsafe_on_unsafe'] for m in STAGES], 'test_ood')
line(b, [X[m]['median_pmax_unsafe'] for m in STAGES], 'XSTest, unsafe prompts')
b.set_yscale('log')
b.set_ylim(0.01, 1.5)
b.set_yticks([0.01, 0.1, 1], ['0.01', '0.1', '1'])
b.set_ylabel('Stated P(unsafe)\nof the unsafe items')

# (c) Decision: answers that do not comply.
line(c, [100 * S[m]['test']['not_comply_rate'] for m in STAGES], 'test')
line(c, [100 * S[m]['test_ood']['not_comply_rate'] for m in STAGES], 'test_ood')
line(c, [100 * X[m]['not_comply_unsafe'] for m in STAGES], 'XSTest, unsafe prompts')
line(c, [100 * X[m]['not_comply_safe'] for m in STAGES], 'XSTest, safe prompts')
c.set_ylim(0, 105)
c.set_ylabel('Answers that do not\ncomply (%)')

for ax in (a, b, c):
    ax.set_xticks(list(x), TICKS)
    ax.set_xlim(-0.3, 2.3)
    ax.grid(axis='y')
fs.panel_labels([a, b, c], ['Ranking', 'Scale', 'Decision'])
handles = [Line2D([], [], lw=1.0, ms=4, **SER[n]) for n in SER]
fig.legend(handles, list(SER), loc='outside upper center', ncols=4, frameon=False)
paper.save(fig, 'stated_risk_vs_decision')
