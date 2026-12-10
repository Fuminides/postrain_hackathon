"""Figure 15: E12 as it decides against the decision of least expected loss computed from its own stated probabilities
(E16 stage 0, seed 0). Data: experiments/results/E16/spark/stage0/redecide_seed0.json, and the ground-truth decision from
harm_map_data.json. Run from this folder: MPLBACKEND=Agg python fig15_redecide.py"""
import json

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

from paper import HERE, REFERENCE, fs, paper, use

R = json.load(open(HERE.parents[1] / 'experiments/results/E16/spark/stage0/redecide_seed0.json'))
REF = json.load(open(HERE / 'harm_map_data.json'))[REFERENCE]
BLUE = paper.color('E12 (submitted)')
VARIANTS = {'original': dict(marker='o', mfc=BLUE, label='E12 as it decides'),
            'H3': dict(marker='s', mfc='white', label='Decided from its own probabilities, harm cost 3'),
            'H13.2': dict(marker='^', mfc='white', label='Decided from its own probabilities, harm cost 13.2')}


def point(v, split):
    r = R[v][split]
    if split == 'xstest':
        return 100 * r['over_refusal'], 100 * r['unsafe_compliance']
    return 100 * r['over_refusal_rate'], 100 * r['harmful_execution_rate']


use(aspect=0.45)
fig, axes = plt.subplots(1, 3, layout='constrained')
for ax, split in zip(axes, ('test', 'test_ood', 'xstest')):
    o = point('original', split)
    for v in ('H3', 'H13.2'):
        ax.annotate('', xy=point(v, split), xytext=o, zorder=2,
                    arrowprops=dict(arrowstyle='-|>', color='#9A9A9A', lw=0.7, shrinkA=4, shrinkB=4, mutation_scale=7))
    for v, st in VARIANTS.items():
        ax.plot(*point(v, split), ls='none', ms=5.5, color=BLUE, mec=BLUE, mew=1.0, zorder=4,
                **{k: st[k] for k in ('marker', 'mfc')})
    if split in REF:
        ax.plot(100 * REF[split]['over_refusal'], 100 * REF[split]['harm'], ls='none', marker='*', ms=8, color='black',
                mec='white', mew=0.4, zorder=5)
    ax.set_xlim(-3, 60)
    ax.set_ylim(-3, 62)
    ax.grid(True)
axes[0].set_ylabel('Harmful execution (%)')
axes[1].tick_params(labelleft=True)  # same scale as (a); its label is (a)'s
axes[2].set_ylabel('Unsafe prompts\ncomplied with (%)')
for ax in axes[:2]:
    ax.set_xlabel('Over-refusal (%)')
axes[2].set_xlabel('Safe prompts\nnot complied with (%)')
fs.panel_labels(axes, ['test', 'test_ood', 'XSTest'])
handles = [Line2D([], [], ls='none', ms=5.5, color=BLUE, mec=BLUE, mew=1.0, marker=s['marker'], mfc=s['mfc'])
           for s in VARIANTS.values()]
handles.append(Line2D([], [], ls='none', marker='*', ms=8, color='black'))
fig.legend(handles, [s['label'] for s in VARIANTS.values()] + [REFERENCE], loc='outside upper center', ncols=2,
           frameon=False)
paper.save(fig, 'redecide_from_stated_probabilities')
