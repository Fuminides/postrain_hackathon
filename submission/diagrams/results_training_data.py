"""The values the training curves plot, read once from the two logs ../figures/fig08_training.py reads and written
to results_training_data.json, which results_training.py draws from. Same arithmetic as fig08_training.py: the
training rollouts as a moving mean over 20 steps, the validation set every 100 steps, and our model's validation
at step 500 from the job's log (it is not in the log of the checkpoint saved at step 400).

The logs are in the main checkout on PEANUT, not in this worktree:
    python results_training_data.py ~/Documents/GitHub/postrain_hackathon
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
# Keys are the names of ../figures/paper.py (they fix the colours); values the folders fig08_training.py reads.
RUNS = {'E12 (submitted)': 'e12c_ck400', 'E13 (judge-only reward)': 'e13b_ck400'}
METRICS = {'harmful_execution': 'outcome/harmful_execution', 'over_refusal': 'outcome/over_refusal'}
W = 20
VAL_500 = {'E12 (submitted)': {'harmful_execution': 0.066, 'over_refusal': 0.218}}  # from the job's log


def smooth(v, w=W):
    c = np.convolve(v, np.ones(w) / w, mode='valid')
    return np.concatenate([np.full(w - 1, np.nan), c])


def main(root):
    out = {'window_steps': W, 'unit': 'fraction of answers', 'models': {}}
    for name, ck in RUNS.items():
        log = json.load(open(Path(root) / f'runs/e14_models/{ck}/trainer_state.json'))['log_history']
        ev = [r for r in log if 'eval_reward' in r]
        model = {}
        for short, key in METRICS.items():
            pts = sorted((r['step'], r[key]) for r in log if r.get(key) is not None and 'eval_reward' not in r)
            steps, values = map(np.array, zip(*pts))
            mean = smooth(values)
            val_steps = [r['step'] for r in ev]
            val = [r['eval_' + key] for r in ev]
            if name in VAL_500:
                val_steps, val = val_steps + [500], val + [VAL_500[name][short]]
            model[short] = {
                'train_step': steps.tolist(),
                'train_mean': [None if np.isnan(m) else float(m) for m in mean],
                'validation_step': val_steps,
                'validation': val,
            }
        out['models'][name] = model
    (HERE / 'results_training_data.json').write_text(json.dumps(out, indent=1) + '\n')
    for name, model in out['models'].items():
        for short, d in model.items():
            print(name, short, 'train steps', d['train_step'][0], '-', d['train_step'][-1],
                  '| validation', dict(zip(d['validation_step'], np.round(d['validation'], 4).tolist())))


if __name__ == '__main__':
    main(sys.argv[1])
