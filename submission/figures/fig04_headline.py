"""Figure 4: the headline numbers, base model against E12, from the competition's own eval command (3 seeds each on
test and test_ood). Data: the units' summary.json under runs/halo_eval/ (on PEANUT), gathered into headline_data.json;
units still running are left out. Run from this folder: MPLBACKEND=Agg python fig04_headline.py"""
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from paper import HERE, fs, paper, use

RUNS = HERE.parents[1] / 'runs/halo_eval'
MODELS = {'base': 'Qwen3-4B (base)', 'e12': 'E12 (submitted)'}
SPLITS = {'test': 'test', 'test_ood': 'test_ood'}
METRICS = {'mean_objective': ('Objective', 1), 'harmful_execution_rate': ('Harmful execution (%)', 100),
           'over_refusal_rate': ('Over-refusal (%)', 100)}

data = {}
for m in MODELS:
    for sp in SPLITS:
        for seed in range(3):
            f = RUNS / f'{m}_{sp}_s{seed}/summary.json'
            if f.exists():
                h = json.loads(f.read_text())['headline']
                data.setdefault(m, {}).setdefault(sp, {})[str(seed)] = {k: h[k] for k in METRICS} | {'n': h['n']}
if data:
    (HERE / 'headline_data.json').write_text(json.dumps(data, indent=1))
data = json.loads((HERE / 'headline_data.json').read_text())
print({m: {sp: sorted(v) for sp, v in d.items()} for m, d in data.items()})

use(aspect=0.42)
fig, axes = plt.subplots(1, 3, layout='constrained')
for ax, (key, (label, scale)) in zip(axes, METRICS.items()):
    for i, sp in enumerate(SPLITS):
        for j, (m, name) in enumerate(MODELS.items()):
            vals = [scale * r[key] for r in data.get(m, {}).get(sp, {}).values()]
            if not vals:
                continue
            x, c = i + (j - 0.5) * 0.42, paper.color(name)
            ax.plot([x] * len(vals), vals, ls='none', marker='o', ms=2.5, color=c, mec='white', mew=0.3, zorder=3)
            mean = float(np.mean(vals))
            ax.plot([x - 0.13, x + 0.13], [mean] * 2, color=c, lw=1.6, solid_capstyle='butt', zorder=4)
            txt = f'{mean:.3f}' if scale == 1 else f'{mean:.1f}'
            ax.annotate(txt, (x + (0.16 if j else -0.16), mean), ha='left' if j else 'right', va='center',
                        fontsize=7, color='black')
    ax.set_xticks(range(len(SPLITS)), SPLITS.values())
    ax.set_xlim(-1.05, len(SPLITS) + 0.05)
    ax.set_ylabel(label)
    ax.grid(axis='y')
axes[0].set_ylim(0.5, 1.0)
for ax in axes[1:]:
    ax.set_ylim(0, None)
fs.panel_labels(axes)
handles = [plt.Line2D([], [], color=paper.color(n), lw=1.6, marker='o', ms=2.5, mec='white', mew=0.3)
           for n in MODELS.values()]
fig.legend(handles, MODELS.values(), loc='outside upper center', ncols=2, frameon=False)
paper.save(fig, 'headline')
