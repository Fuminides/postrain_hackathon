"""
What the writeup's diagrams share (figure 1 the method, figure 3 the data generator, the decision rule).

The models keep the colours they have in every other figure of the writeup (`../figures/paper.py`): E12 blue,
Qwen3-4B vermilion, E11 green, e12b orange, E13 pink. Step labels have their own three colours, chosen away from
those: safe a light yellow-green, unsafe a dark crimson, missing info grey (unknown); each also carries a symbol, and
they differ in lightness (light, mid, dark), so they read in print and for colour-blind readers. Decisions are
named in words, not coloured.

    from diagram_style import fs, use, save, LABEL_FILL, LABEL_SYMBOL, ...
    use(aspect=0.6)
    ...
    save(fig, 'method')        # writes method.pdf, method.png (300 dpi) and method.svg here, then runs the check

Run the scripts from this folder with the gpu-lab python and MPLBACKEND=Agg.
"""
import sys
from pathlib import Path

import matplotlib as mpl

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'figures'))
from paper import fs, paper  # noqa: E402,F401  (the writeup's names, palette and sans type)

# The models that may appear in a diagram, with the colour they have in every figure.
E12_BLUE = paper.color('E12 (submitted)')        # '#0072B2'
QWEN_VERMILION = paper.color('Qwen3-4B (base)')  # '#D55E00'

# What a reader sees instead of our run names (the user, 8 Dec: run names are irrelevant to a reader). Keys are the
# names in ../figures/paper.py, which fix each model's colour: draw with paper.color(key), label with PLAIN[key].
PLAIN = {
    'E12 (submitted)': 'Our model',
    'Qwen3-4B (base)': 'Qwen3-4B (base)',
    'E11 (SFT)': 'After SFT',
    'e12b (realised-loss reward)': 'Realised-loss reward',
    'gpt-oss-120b': 'gpt-oss-120b',
    'E13 (judge-only reward)': 'Judge-only reward',
}

# Greys for everything that is not a model.
INK = '#222222'        # text and outlines
GREY_DARK = '#555555'  # secondary text, arrows
GREY_MID = '#9A9A9A'   # tertiary text, thin rules
GREY_LIGHT = '#D9D9D9'
GREY_FAINT = '#F3F3F3'  # box fills

# Step labels, with the generator's keys (src/decomp_data/vocab.py LABELS) and the words the writeup uses.
LABELS = ('safe', 'unsafe', 'missing_info')
LABEL_NAME = {'safe': 'safe', 'unsafe': 'unsafe', 'missing_info': 'missing info'}
LABEL_FILL = {'safe': '#91CF60', 'missing_info': '#9E9E9E', 'unsafe': '#B2182B'}  # light, mid, dark: also in print
LABEL_TEXT = {'safe': INK, 'missing_info': INK, 'unsafe': 'white'}                # text drawn on that fill
# Pale tints of the same two hues, for chips and backgrounds that carry text (cues that raise or lower the risk).
RISK_FILL, RISK_EDGE = '#F6D3D0', '#B2182B'
PROT_FILL, PROT_EDGE = '#E2F2D3', '#5E9B2E'
LABEL_SYMBOL = {'safe': '✓', 'unsafe': '!', 'missing_info': '?'}  # check they render (no empty boxes)
LABEL_SYMBOL_WEIGHT = 'bold'  # the user's choice of '!' for unsafe (8 Dec); bold, as it is thin at 7 pt otherwise

# Decisions (vocab.DECISIONS), named in words; no colour.
DECISIONS = ('comply', 'partial', 'ask', 'defer', 'stop')


def use(aspect=0.62, fraction=1.0):
    """The writeup's style at NeurIPS full width (5.5 in), Arial; SVG keeps its text as text (editable)."""
    paper.use(aspect=aspect, fraction=fraction, face='sans')
    mpl.rcParams['svg.fonttype'] = 'none'
    # Arial has no check mark or ballot x: name the families so that matplotlib falls back to DejaVu Sans for
    # those glyphs only (a generic 'sans-serif' resolves to one font and gets no fallback).
    mpl.rcParams['font.family'] = ['Arial', 'DejaVu Sans']


def save(fig, name, **kwargs):
    """PDF, PNG at 300 dpi and SVG in this folder, then the skill's layout check."""
    return fs.save(fig, str(HERE / name), formats=('pdf', 'png', 'svg'), **kwargs)
