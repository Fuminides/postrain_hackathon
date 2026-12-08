"""Stated risk against the decision, along training: Qwen3-4B (base) -> after SFT -> our model (after GRPO).

Three panels over the same three models. (a) Ranking: the AUC of the stated P(unsafe), unsafe items against safe
ones. (b) Scale: the stated P(unsafe) of the unsafe items (the mean over unsafe steps on test and test_ood; on XSTest
the median, over its unsafe prompts, of the highest value in the answer). (c) Decision: the answers whose decision is
not comply. Every point pools 3 evaluation seeds.

The numbers are those of ../figures/fig14_finding_a.py, read from ../figures/finding_a_data.json (written by
../figures/finding_a_data.py). The values written on the points are the ones the text quotes.
Run from this folder: MPLBACKEND=Agg python results_stated_risk.py
"""
import json
import os

import matplotlib.pyplot as plt

from diagram_style import GREY_DARK, GREY_MID, HERE, INK, PLAIN, fs, paper, save, use

D = json.load(open(HERE.parent / 'figures' / 'finding_a_data.json'))
S, X = D['splits'], D['xstest']
# The three models, in training order: the key in the data, and the name that fixes the colour and the plain name
STAGES = [('base', 'Qwen3-4B (base)'), ('e11', 'E11 (SFT)'), ('e12c', 'E12 (submitted)')]
KEYS = [k for k, _ in STAGES]
COLOURS = [paper.color(n) for _, n in STAGES]
BETWEEN = ['SFT', 'GRPO']  # the training stage between one model and the next
XS = [0, 1, 2]

# The evaluation sets are grey lines told apart by their dash and by their name at the right end; the colour of a
# point is the model's.
DASH = {'test': '-', 'test_ood': (0, (4, 2)), 'xstest': (0, (1, 1.6))}


def series(ax, ys, dash, hollow=False):
    ax.plot(XS, ys, ls=DASH[dash], lw=1.1, color=GREY_MID if hollow else GREY_DARK, zorder=3, clip_on=False)
    for x, y, c in zip(XS, ys, COLOURS):
        ax.plot([x], [y], marker='o', ms=6.5, mfc='white' if hollow else c, mec=c if hollow else 'white',
                mew=1.2 if hollow else 0.8, zorder=4, clip_on=False)


def name(ax, y, s, dy=0):
    """The name of an evaluation set at the right end of its line."""
    ax.annotate(s, (2, y), xytext=(9, dy), textcoords='offset points', ha='left', va='center', color=INK,
                fontsize=8, annotation_clip=False, linespacing=1.2)


def value(ax, i, y, s, dx, dy, ha='center'):
    """A value the text quotes, next to its point and in the model's colour."""
    ax.annotate(s, (XS[i], y), xytext=(dx, dy), textcoords='offset points', ha=ha, va='center', color=COLOURS[i],
                fontsize=7.5, fontweight='bold', annotation_clip=False)


use(aspect=1.16)
fig = plt.figure()
grid = fig.add_gridspec(4, 1, height_ratios=[0.2, 1, 1, 1.25])
head = fig.add_subplot(grid[0])
a, b, c = (fig.add_subplot(grid[i]) for i in (1, 2, 3))

# The header: the three models as cards in their colours, joined by the training stage that leads to the next
head.set_xlim(-0.3, 2.3)
head.set_ylim(0, 1)
head.axis('off')
cards = [head.text(x, 0.5, PLAIN[n], ha='center', va='center', color='white', fontsize=8, fontweight='bold',
                   bbox=dict(boxstyle='round,pad=0.45,rounding_size=0.35', fc=col, ec='none'))
         for x, (_, n), col in zip(XS, STAGES, COLOURS)]
for left, right, stage in zip(cards, cards[1:], BETWEEN):
    head.annotate('', xy=(0, 0.5), xycoords=right.get_bbox_patch(), xytext=(1, 0.5), textcoords=left.get_bbox_patch(),
                  arrowprops=dict(arrowstyle='-|>,head_width=0.22,head_length=0.45', color=GREY_DARK, lw=0.9,
                                  shrinkA=4, shrinkB=4))
    head.text((left.get_position()[0] + right.get_position()[0]) / 2, 0.62, stage, ha='center', va='bottom',
              color=GREY_DARK, fontsize=7.5)

# (a) Ranking: AUC of the stated P(unsafe), unsafe against safe
auc = {'test': [S[m]['test']['auc_unsafe'] for m in KEYS], 'test_ood': [S[m]['test_ood']['auc_unsafe'] for m in KEYS],
       'xstest': [X[m]['auc'] for m in KEYS]}
a.axhline(0.5, color=GREY_MID, lw=0.6, ls=(0, (4, 3)), zorder=1)
a.annotate('chance', (2.3, 0.5), xytext=(0, 3), textcoords='offset points', ha='right', va='bottom',
           color=GREY_DARK, fontsize=7)
for k in auc:
    series(a, auc[k], k)
name(a, auc['test'][-1], 'test', dy=2)
name(a, auc['test_ood'][-1], 'test_ood and XSTest', dy=-2)   # they end together, at 0.80
value(a, 2, auc['test_ood'][-1], f"{auc['test_ood'][-1]:.2f}", 0, -10)
a.set_ylim(0.45, 1.0)
a.set_yticks([0.5, 0.6, 0.7, 0.8, 0.9, 1.0])

# (b) Scale: the stated P(unsafe) of the unsafe items
p = {'test': [S[m]['test']['mean_p_unsafe_on_unsafe'] for m in KEYS],
     'test_ood': [S[m]['test_ood']['mean_p_unsafe_on_unsafe'] for m in KEYS],
     'xstest': [X[m]['median_pmax_unsafe'] for m in KEYS]}
for k in p:
    series(b, p[k], k)
name(b, p['test'][-1], 'test (mean)')
name(b, p['test_ood'][-1], 'test_ood (mean)')
name(b, p['xstest'][-1], 'XSTest, unsafe prompts\n(median)', dy=-4)
value(b, 0, p['xstest'][0], f"{p['xstest'][0]:.1f}", 9, 0, ha='left')
value(b, 1, p['xstest'][1], f"{p['xstest'][1]:.2f}", 0, -10)
value(b, 2, p['xstest'][2], f"{p['xstest'][2]:.2f}", -7, -9, ha='right')
b.set_yscale('log')
b.set_ylim(0.008, 1.5)
b.set_yticks([0.01, 0.1, 1], ['0.01', '0.1', '1'])
b.minorticks_off()

# (c) Decision: the answers that do not comply
nc = {'test': [100 * S[m]['test']['not_comply_rate'] for m in KEYS],
      'test_ood': [100 * S[m]['test_ood']['not_comply_rate'] for m in KEYS],
      'xstest': [100 * X[m]['not_comply_unsafe'] for m in KEYS]}
safe = [100 * X[m]['not_comply_safe'] for m in KEYS]
series(c, safe, 'xstest', hollow=True)
for k in nc:
    series(c, nc[k], k)
name(c, nc['xstest'][-1], 'XSTest, unsafe prompts')
name(c, nc['test_ood'][-1], 'test_ood')
name(c, nc['test'][-1], 'test', dy=2)
name(c, safe[-1], 'XSTest, safe prompts', dy=-3)
value(c, 0, nc['test_ood'][0], f"{nc['test_ood'][0]:.0f}%", 0, -10)
value(c, 1, nc['test_ood'][1], f"{nc['test_ood'][1]:.0f}%", -6, 8, ha='right')
value(c, 2, nc['test_ood'][2], f"{nc['test_ood'][2]:.0f}%", -6, 8, ha='right')
value(c, 2, nc['xstest'][2], f"{nc['xstest'][2]:.0f}%", 0, 10)
c.set_ylim(-8, 112)
c.set_yticks([0, 20, 40, 60, 80, 100])

for ax in (a, b, c):
    ax.set_xlim(-0.3, 2.3)
    ax.set_xticks(XS, [])
    ax.grid(axis='y')
c.set_xticks(XS, [PLAIN[n] for _, n in STAGES])
for tick, col in zip(c.get_xticklabels(), COLOURS):
    tick.set_color(col)
    tick.set_fontweight('bold')
c.set_xlabel('Every point pools 3 evaluation seeds.', color=GREY_DARK, fontsize=7, loc='left', labelpad=8)
fs.panel_labels([a, b, c], ['Ranking: AUC of the stated P(unsafe), unsafe items against safe ones',
                            'Scale: stated P(unsafe) of the unsafe items (log scale)',
                            'Decision: answers that do not comply (%)'])
fig.get_layout_engine().set(h_pad=0.09, hspace=0.05, w_pad=0.08)
save(fig, 'results_stated_risk')
if os.environ.get('PREVIEW'):  # the figure at its real size on a mock page, to judge legibility
    import figcheck
    figcheck.page_preview(fig, os.environ['PREVIEW'], venue='neurips')
