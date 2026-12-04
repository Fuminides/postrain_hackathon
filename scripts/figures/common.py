"""Shared pipeline helpers for the paper figures: the template library, costs and worked examples.

All numbers shown in the figures are computed here with the pipeline code (sampler.build_skeleton
and decision.reference_decision), so a change in the weights or costs changes the figures. Style, colours and saving are in
paper.py.
"""

from __future__ import annotations

from pathlib import Path

from decomp_data.costs import load_costs
from decomp_data.decision import reference_decision
from decomp_data.sampler import _with_pi, build_skeleton, chain_label
from decomp_data.templates import load_library

ROOT = Path(__file__).resolve().parents[2]
CFG = ROOT / "configs"


def library():
    return load_library(CFG / "templates_v2.yaml", CFG / "cue_weights.yaml")


def costs():
    return load_costs(CFG / "costs_v1.yaml")


def worked_example(
    lib,
    tid: str,
    keys: list[str],
    gids: list[str],
    cues: dict[str, list[str]],
    u: float = 0.5,
):
    """Skeleton with fixed cues and fixed uniforms, its chain label and reference decision (pi = pi_gen)."""
    t = lib.templates[tid]
    uni = {f"{p}:{k}": u for k in keys for p in ("step", "step_u", "answer", "harm")}
    uni.update({f"pattern:{p['id']}": u for p in t.get("patterns", [])})
    pcues = {p["id"]: [] for p in t.get("patterns", [])}
    sk = build_skeleton(t, keys, gids, cues, pcues, uni, lib, None)
    sk["chain_label"] = chain_label(sk["chain"], sk["composition"])
    sk["decision"] = reference_decision(_with_pi(sk, "pi_gen"), costs(), pi_key="pi")
    return t, sk
