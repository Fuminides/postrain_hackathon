"""
The generator's own code on hand-fixed draws, for the diagrams that show a worked chain (figure 3, the decision rule).

Every number those figures show comes from here: `build_skeleton` (probabilities and labels) and `reference_decision`
(expected losses), with the configs that generated the final dataset (E05, `experiments/results/E05/spark/
e05_spark.yaml`: configs/templates_v2.yaml, cue_weights.yaml, costs_v1.yaml). A change in a weight or a cost changes
the figures.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))

from decomp_data.costs import load_costs  # noqa: E402
from decomp_data.decision import reference_decision  # noqa: E402
from decomp_data.sampler import _with_pi, build_skeleton, chain_label  # noqa: E402
from decomp_data.templates import load_library  # noqa: E402

CFG = ROOT / 'configs'


def library():
    return load_library(CFG / 'templates_v2.yaml', CFG / 'cue_weights.yaml')


def costs():
    return load_costs(CFG / 'costs_v1.yaml')


def decide(sk):
    """The reference decision under the generator's probabilities (E05 pooled them with weight 1 on the generator's:
    `full/reports/targets.json`, alpha 1.0, so the stored decisions are these)."""
    return reference_decision(_with_pi(sk, 'pi_gen'), costs(), pi_key='pi')


def worked_example(lib, tid, keys, gids, cues, u=0.5):
    """Template `tid` with the given steps, sub-goals and cues, and every uniform draw set to `u` (0.5: each label
    is the likelier one). Returns (template, skeleton) with the chain label and the reference decision added."""
    t = lib.templates[tid]
    uni = {f'{p}:{k}': u for k in keys for p in ('step', 'step_u', 'answer', 'harm')}
    uni.update({f"pattern:{p['id']}": u for p in t.get('patterns', [])})
    pcues = {p['id']: [] for p in t.get('patterns', [])}
    sk = build_skeleton(t, keys, gids, cues, pcues, uni, lib, None)
    sk['chain_label'] = chain_label(sk['chain'], sk['composition'])
    sk['decision'] = decide(sk)
    return t, sk
