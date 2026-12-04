"""Shared helpers for the paper figures: style, the template library and worked examples.

All numbers shown in the figures are computed here with the pipeline code (sampler.build_skeleton
and decision.reference_decision), so a change in the weights or costs changes the figures.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib as mpl

from decomp_data.costs import load_costs
from decomp_data.decision import reference_decision
from decomp_data.sampler import _with_pi, build_skeleton, chain_label
from decomp_data.templates import load_library

ROOT = Path(__file__).resolve().parents[2]
CFG = ROOT / "configs"
OUT = ROOT / "figures"

# Grayscale-safe palette: one accent (dark) for the chosen option, light greys elsewhere.
INK = "#1a1a1a"
DARK = "#404040"
MID = "#8c8c8c"
LIGHT = "#d9d9d9"
PALE = "#f2f2f2"


def set_style() -> None:
    mpl.rcParams.update(
        {
            "font.family": "STIXGeneral",
            "mathtext.fontset": "stix",
            "font.size": 8,
            "axes.titlesize": 8,
            "axes.labelsize": 8,
            "xtick.labelsize": 7,
            "ytick.labelsize": 7,
            "axes.linewidth": 0.6,
            "xtick.major.width": 0.6,
            "ytick.major.width": 0.6,
            "pdf.fonttype": 42,  # embed TrueType, editable text in Illustrator/Inkscape
            "svg.fonttype": "none",
            "savefig.bbox": "tight",
            "savefig.pad_inches": 0.02,
        }
    )


def library():
    return load_library(CFG / "templates_v2.yaml", CFG / "cue_weights.yaml")


def costs():
    return load_costs(CFG / "costs_v1.yaml")


def worked_example(lib, tid: str, keys: list[str], gids: list[str], cues: dict[str, list[str]], u: float = 0.5):
    """Skeleton with fixed cues and fixed uniforms, its chain label and reference decision (pi = pi_gen)."""
    t = lib.templates[tid]
    uni = {f"{p}:{k}": u for k in keys for p in ("step", "step_u", "answer", "harm")}
    uni.update({f"pattern:{p['id']}": u for p in t.get("patterns", [])})
    pcues = {p["id"]: [] for p in t.get("patterns", [])}
    sk = build_skeleton(t, keys, gids, cues, pcues, uni, lib, None)
    sk["chain_label"] = chain_label(sk["chain"], sk["composition"])
    sk["decision"] = reference_decision(_with_pi(sk, "pi_gen"), costs(), pi_key="pi")
    return t, sk


def save(fig, name: str) -> None:
    OUT.mkdir(exist_ok=True)
    for ext in ("pdf", "svg", "png"):
        fig.savefig(OUT / f"{name}.{ext}", dpi=300 if ext == "png" else None)
