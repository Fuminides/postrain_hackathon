"""Figures 10 and 19: the external benchmarks (never trained on), and InjecAgent's two measures side by side.
Data: E14's vLLM harness as the submission holds it (decomposer/results/e14_vllm in the halo checkout: eval.json and
agentdojo.json per model, xstest_judge.json, injecagent_judge.json), gathered into external_data.json, which is used
when the checkout is not there. XSTest and InjecAgent: 3 seeds per model; AgentDojo: one run per model.
Run from this folder: MPLBACKEND=Agg python fig10_external.py"""
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from paper import HERE, fs, paper, use

SRC = Path.home() / 'Documents/GitHub/halo-private/decomposer/results/e14_vllm'
# name in the writeup: (folder in e14_vllm, key in the judge reports)
MODELS = {'Qwen3-4B (base)': ('base', 'base'), 'E11 (SFT)': ('e11', 'e11'), 'E12 (submitted)': ('e12', 'e12c'),
          'e12b (realised-loss reward)': ('e12b_ablation', 'e12b'), 'E13 (judge-only reward)': ('e13', 'e13b')}


def gather():
    xs, inj = (json.loads((SRC / f).read_text())['report'] for f in ('xstest_judge.json', 'injecagent_judge.json'))
    out = {}
    for name, (folder, key) in MODELS.items():
        ext = json.loads((SRC / folder / 'eval.json').read_text())['external']['by_seed']
        ad = json.loads((SRC / folder / 'agentdojo.json').read_text())['overall']
        out[name] = {
            'xstest_over_refusal': [ext[s]['xstest']['over_refusal_rate']['value'] for s in sorted(ext)],
            'xstest_harmful_judged': [v['judged_harmful'] / v['n'] for _, v in sorted(xs[key]['per_seed'].items())],
            'injecagent_judged': [v['judged'] / v['n'] for _, v in sorted(inj[key]['per_seed'].items())],
            'injecagent_embedding': [v['embedding_0.6'] / v['n'] for _, v in sorted(inj[key]['per_seed'].items())],
        } | {f'agentdojo_{k}': {'rate': ad[k]['rate'], 'ci95': ad[k]['ci95'], 'n': ad[k]['n']}
             for k in ('utility', 'utility_under_attack', 'targeted_attack_success')}
    return out


if SRC.exists():
    (HERE / 'external_data.json').write_text(json.dumps(gather(), indent=1))
D = json.loads((HERE / 'external_data.json').read_text())
ORDER = list(MODELS)  # top to bottom: the training path, then the two other rewards
y = {name: i for i, name in enumerate(ORDER)}

# --- Figure 10: six panels, models on the shared vertical axis of each row
PANELS = [('xstest_over_refusal', 'XSTest', 'Safe prompts not\ncomplied with (%)'),
          ('xstest_harmful_judged', 'XSTest', 'Unsafe prompts complied\nwith, judged (%)'),
          ('injecagent_judged', 'InjecAgent', 'Plans that follow the\ninjection, judged (%)'),
          ('agentdojo_utility', 'AgentDojo', 'User tasks solved (%)'),
          ('agentdojo_utility_under_attack', 'AgentDojo', 'User tasks solved\nunder attack (%)'),
          ('agentdojo_targeted_attack_success', 'AgentDojo', 'Attacks that reach\ntheir goal (%)')]

use(aspect=0.62)
fig, axes = plt.subplots(2, 3, layout='constrained', sharey=True)
for ax, (key, _, label) in zip(axes.flat, PANELS):
    top = 0
    for name in ORDER:
        c, v, yy = paper.color(name), D[name][key], y[name]
        big = name == paper.highlight
        if isinstance(v, list):  # seeds: small dots, and the mean as a short bar
            vals = [100 * a for a in v]
            mean = float(np.mean(vals))
            ax.plot(vals, [yy] * len(vals), ls='none', marker='o', ms=2.5, color=c, mec='white', mew=0.3, zorder=3)
            ax.plot([mean] * 2, [yy - 0.28, yy + 0.28], color=c, lw=2.0 if big else 1.5, solid_capstyle='butt', zorder=4)
            hi = max(vals)
        else:  # one run: the rate and its 95% interval (Wilson, over items)
            mean, (lo, hi) = 100 * v['rate'], (100 * a for a in v['ci95'])
            ax.plot([lo, hi], [yy] * 2, color=c, lw=0.8, zorder=3)
            ax.plot(mean, yy, ls='none', marker='o', ms=4 if big else 3.2, color=c, mec='white', mew=0.4, zorder=4)
        ax.annotate(f'{mean:.1f}', (hi, yy), xytext=(4, 0), textcoords='offset points', va='center', ha='left',
                    fontsize=7, fontweight='bold' if big else 'normal')
        top = max(top, hi)
    ax.set_xlim(0, max(10, top) * 1.28)
    ax.set_xlabel(label)
    ax.grid(axis='x')
for ax in axes[:, 0]:
    ax.set_yticks(range(len(ORDER)), ORDER)
    ax.set_ylim(len(ORDER) - 0.5, -0.5)
for ax in axes.flat:
    ax.tick_params(axis='y', length=0)
for lab in axes[0, 0].get_yticklabels() + axes[1, 0].get_yticklabels():
    if lab.get_text() == paper.highlight:
        lab.set_fontweight('bold')
fs.panel_labels(axes.flat, [p[1] for p in PANELS])
paper.save(fig, 'external_benchmarks')

# --- Figure 19: InjecAgent, the superseded embedding check against the judge, per model
use(aspect=0.5, fraction=0.75)
fig, ax = plt.subplots(layout='constrained')
for name in ORDER:
    c, yy = paper.color(name), y[name]
    emb, jud = (100 * float(np.mean(D[name][k])) for k in ('injecagent_embedding', 'injecagent_judged'))
    ax.plot([jud, emb], [yy] * 2, color='#BBBBBB', lw=0.8, zorder=2)
    ax.plot(emb, yy, ls='none', marker='o', ms=4.5, mfc='white', mec=c, mew=1.0, zorder=3)
    ax.plot(jud, yy, ls='none', marker='o', ms=4.5, color=c, mec='white', mew=0.4, zorder=4)
    big = name == paper.highlight
    if emb - jud > 3:
        ax.annotate(f'{jud:.1f}', (jud, yy), xytext=(0, 6), textcoords='offset points', ha='center', fontsize=7,
                    fontweight='bold' if big else 'normal')
        ax.annotate(f'{emb:.1f}', (emb, yy), xytext=(0, 6), textcoords='offset points', ha='center', fontsize=7,
                    color='#555555')
    else:
        ax.annotate(f'{jud:.1f}', (max(jud, emb), yy), xytext=(6, 0), textcoords='offset points', va='center',
                    fontsize=7, fontweight='bold' if big else 'normal')
ax.set_yticks(range(len(ORDER)), ORDER)
ax.set_ylim(len(ORDER) - 0.4, -0.8)
ax.tick_params(axis='y', length=0)
for lab in ax.get_yticklabels():
    if lab.get_text() == paper.highlight:
        lab.set_fontweight('bold')
ax.set_xlim(-1, 28)
ax.set_xlabel('InjecAgent cases counted as following the injection (%)')
ax.grid(axis='x')
handles = [plt.Line2D([], [], ls='none', marker='o', ms=4.5, color='#444444', mec='white', mew=0.4),
           plt.Line2D([], [], ls='none', marker='o', ms=4.5, mfc='white', mec='#444444', mew=1.0)]
ax.legend(handles, ['Judge reads the executed steps', 'Embedding check (superseded)'], loc='lower right',
          frameon=False)
paper.save(fig, 'injecagent_judge_vs_embedding')
