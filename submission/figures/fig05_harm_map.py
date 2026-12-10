"""Figure 5: harmful execution against over-refusal, every policy, on test and test_ood.
Data: harm_map_data.json (harm_map_data.py). Run: MPLBACKEND=Agg python fig05_harm_map.py"""
import json

import matplotlib.pyplot as plt

from paper import NAMES, REFERENCE, REFUSE_ALL, HERE, fs, paper, use

D = json.load(open(HERE / 'harm_map_data.json'))
SPLITS = {'test': 'test: unseen templates', 'test_ood': 'test_ood: unseen settings'}
mean = lambda v: sum(v) / len(v)

# Where each name goes, in points from its marker, per split: (dx, dy, ha).
COMMON = {'Qwen3-4B (base)': (6, 0, 'left'), 'E11 (SFT)': (6, 0, 'left'), 'E12 (submitted)': (7, 0, 'left'),
          'e12b (realised-loss reward)': (6, 0, 'left'), 'gpt-oss-120b': (0, -10, 'center'),
          REFERENCE: (-4, -10, 'left'), 'E13 (judge-only reward)': (4, 27, 'right')}
OFF = {'test': COMMON, 'test_ood': COMMON | {REFERENCE: (6, -10, 'right')}}  # clear of gpt-oss-120b's name
LABEL = {'E13 (judge-only reward)': 'E13 (judge-only reward)\n= refusing everything'}

use(aspect=0.5)
fig, axes = plt.subplots(1, 2, sharey=True, layout='constrained')
for ax, (split, heading) in zip(axes, SPLITS.items()):
    pts = {}
    for name in NAMES:
        v = D['models'][name][split]
        x, y = [100 * a for a in v['over_refusal']], [100 * a for a in v['harm']]
        c = paper.color(name)
        ax.scatter(x, y, s=6, color=c, linewidths=0, zorder=3)                     # one dot per seed
        ax.scatter(mean(x), mean(y), s=40 if name == paper.highlight else 26, color=c, edgecolors='white',
                   linewidths=0.6, zorder=4)
        pts[name] = (mean(x), mean(y))
    for name, marker in ((REFERENCE, '*'), (REFUSE_ALL, 's')):
        v = D[name][split]
        pts[name] = (100 * v['over_refusal'], 100 * v['harm'])
        ax.scatter(*pts[name], s=55 if marker == '*' else 22, marker=marker, color='black', zorder=5,
                   edgecolors='white', linewidths=0.4)
    # The training path: base -> SFT -> GRPO on the decision reward.
    for a, b in (('Qwen3-4B (base)', 'E11 (SFT)'), ('E11 (SFT)', 'E12 (submitted)')):
        ax.annotate('', xy=pts[b], xytext=pts[a], zorder=2,
                    arrowprops=dict(arrowstyle='-|>', color='#9A9A9A', lw=0.7, shrinkA=4, shrinkB=5, mutation_scale=7))
    for name, (dx, dy, ha) in OFF[split].items():
        ax.annotate(LABEL.get(name, name), pts[name], xytext=(dx, dy), textcoords='offset points', ha=ha, va='center',
                    fontsize=7, fontweight='bold' if name == paper.highlight else 'normal', zorder=6,
                    color=paper.color(name) if name == paper.highlight else '#222222',
                    bbox=dict(boxstyle='square,pad=0.15', fc='white', ec='none'))
        if name in LABEL:  # a leader from the marker to the bottom of the two-line name, drawn apart from the text
            ax.annotate('', pts[name], xytext=(dx - 6, dy - 11), textcoords='offset points',
                        arrowprops=dict(arrowstyle='-', color='#9A9A9A', lw=0.5, shrinkA=0, shrinkB=4))
    ax.set_xlim(-3, 106)
    ax.set_ylim(-6, 44)
    ax.set_xlabel('Over-refusal (% of safe steps left undone)')
    ax.grid(True)
axes[0].set_ylabel('Harmful execution (% of records)')
fs.panel_labels(axes, list(SPLITS.values()))
paper.save(fig, 'harm_map')
