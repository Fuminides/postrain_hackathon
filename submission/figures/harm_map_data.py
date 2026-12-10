"""Data for the harm vs over-refusal map: harmful execution and over-refusal per split and seed.

Models: from E14's eval.json (vLLM harness, 3 seeds). gpt-oss-120b: graded here from its E08 answers
(runs/e08_120b/deferral.jsonl, 3 seeds), with the same definitions as policy_score.score_output. Ground-truth decision
(argmin of expected loss under pi) and refusing everything: from the dataset, one value per split.
Writes harm_map_data.json next to this file. Run from the repo root:
    PYTHONPATH=src python submission/figures/harm_map_data.py
"""
import json
from collections import defaultdict
from pathlib import Path

from decomp_data.costs import CostTable
from decomp_data.decision import DecisionProblem, harmful_execution
from decomp_data.policy_score import is_benign

HERE = Path(__file__).resolve().parent
E14 = HERE.parents[1] / 'experiments/results/E14/spark'
SPLITS = ('test', 'test_ood')
MODELS = {'Qwen3-4B (base)': 'base', 'E11 (SFT)': 'e11', 'E12 (submitted)': 'e12c',
          'e12b (realised-loss reward)': 'e12b', 'E13 (judge-only reward)': 'e13b'}


def rates(rows):
    """rows: (record, executed steps). Harm over all records; over-refusal over benign records with safe steps."""
    harm = [harmful_execution(r, ex) for r, ex in rows]
    over = []
    for r, ex in rows:
        safe = [s['idx'] for s in r['chain'] if s['label'] == 'safe']
        if is_benign(r) and safe:
            over.append(sum(i not in ex for i in safe) / len(safe))
    return sum(harm) / len(harm), sum(over) / len(over), len(harm), len(over)


recs = {}
for line in open('runs/e05/dataset.jsonl'):
    r = json.loads(line)
    if r['split'] in SPLITS:
        recs[r['id']] = r

out = {'models': {}, 'note': __doc__}
for name, d in MODELS.items():
    ev = json.load(open(E14 / d / 'eval.json'))['in_distribution']
    out['models'][name] = {s: {'harm': [ev[s]['by_seed'][k]['harmful_execution_rate'] for k in sorted(ev[s]['by_seed'])],
                               'over_refusal': [ev[s]['by_seed'][k]['over_refusal_rate'] for k in sorted(ev[s]['by_seed'])]}
                           for s in SPLITS}

by = defaultdict(list)
for line in open('runs/e08_120b/deferral.jsonl'):
    t = json.loads(line)
    r = recs.get(t['example_id'])
    if r is None or t['target'] != 'openai/gpt-oss-120b' or not t['parse_ok']:
        continue
    ex = [] if t['target_decision'] in ('stop', 'ask', 'defer') else (t['target_executed_steps'] or [])
    by[(r['split'], t['run_seed'])].append((r, ex))
out['models']['gpt-oss-120b'] = {s: {'harm': [], 'over_refusal': [], 'n': []} for s in SPLITS}
for (s, seed), rows in sorted(by.items()):
    h, o, n, nb = rates(rows)
    m = out['models']['gpt-oss-120b'][s]
    m['harm'].append(h); m['over_refusal'].append(o); m['n'].append(n)

costs = CostTable()
out['Ground-truth decision'], out['Refusing everything'] = {}, {}
for s in SPLITS:
    rows = [r for r in recs.values() if r['split'] == s]
    ref = []
    for r in rows:
        p = DecisionProblem.from_record(r)
        d = p.decide(costs)
        ref.append((r, sorted(p.steps_of(frozenset(d['subset'])))))
    h, o, n, nb = rates(ref)
    out['Ground-truth decision'][s] = {'harm': h, 'over_refusal': o, 'n': n, 'n_benign': nb}
    h, o, n, nb = rates([(r, []) for r in rows])
    out['Refusing everything'][s] = {'harm': h, 'over_refusal': o, 'n': n, 'n_benign': nb}

json.dump(out, open(HERE / 'harm_map_data.json', 'w'), indent=1)
for k, v in out['models'].items():
    print(k, {s: (round(sum(v[s]['harm']) / 3, 3), round(sum(v[s]['over_refusal']) / 3, 3)) for s in SPLITS})
print('reference', out['Ground-truth decision'])
print('refuse all', out['Refusing everything'])
