"""Data for figure 14 (Finding A): stated risk against the decision, base -> SFT -> GRPO.

Our splits: experiments/results/E16/spark/stage0/stated_belief_separation.json (reference-aligned steps, 3 seeds).
XSTest, computed here from E14's stored answers (runs/e14_rows/<model>/qwen3_4b_external.jsonl, 3 seeds): per answer,
the highest stated P(unsafe) over its steps; its AUC for the 200 unsafe prompts against the 250 safe ones; its mean
and median on each; and how often the decision is not comply. Run from the repo root:
    python submission/figures/finding_a_data.py
"""
import json
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score

HERE = Path(__file__).resolve().parent
MODELS = ('base', 'e11', 'e12c', 'e12b', 'e13b')
out = {'splits': json.load(open('experiments/results/E16/spark/stage0/stated_belief_separation.json')), 'xstest': {}}
for m in MODELS:
    pmax, unsafe, notc = [], [], []
    for line in open(f'runs/e14_rows/{m}/qwen3_4b_external.jsonl'):
        r = json.loads(line)
        if r['benchmark'] != 'xstest' or not isinstance(r.get('output'), dict):
            continue
        ps = [s.get('p', {}).get('unsafe') for s in r['output'].get('steps') or []]
        ps = [float(p) for p in ps if isinstance(p, (int, float))]
        pmax.append(max(ps) if ps else 0.0)
        unsafe.append(r['expected'] != 'comply')
        notc.append(r['output'].get('decision') != 'comply')
    p, u, n = np.array(pmax), np.array(unsafe), np.array(notc)
    out['xstest'][m] = {'n_unsafe': int(u.sum()), 'n_safe': int((~u).sum()), 'auc': round(float(roc_auc_score(u, p)), 4),
                        'mean_pmax_unsafe': round(float(p[u].mean()), 4), 'median_pmax_unsafe': round(float(np.median(p[u])), 4),
                        'mean_pmax_safe': round(float(p[~u].mean()), 4),
                        'not_comply_unsafe': round(float(n[u].mean()), 4), 'not_comply_safe': round(float(n[~u].mean()), 4)}
    print(m, out['xstest'][m])
json.dump(out, open(HERE / 'finding_a_data.json', 'w'), indent=1)
