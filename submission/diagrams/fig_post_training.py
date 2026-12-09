"""
The post-training diagram: post_training.{pdf,png,svg}.

Top row: Qwen3-4B (base) becomes the model after SFT and then our model. Under it, one band per stage:
1. one SFT training example, a request and its target answer (pictograms; the three bars are a schematic, no
   record's values);
2. one GRPO step, as a loop of four boxes;
3. the reward of one answer, and beside it what the same GRPO does with the two control rewards.

Where the words come from (code on exp/spark): the target answer from src/decomp_data/sft.py (policy_target), the
loop and the reward from src/decomp_data/halo_env.py and policy_score.py (score_output with the expected loss), the
settings from the writeup's "Training with Halo" list (submission/writeup/lovable_prompt.md).

The only numbers computed here are the four rates of harmful execution: mean and sd (ddof 1) over the 3 evaluation
seeds on test_ood, read from ../figures/harm_map_data.json (vLLM harness; the same values as ablation_data.csv).

    OMP_NUM_THREADS=2 MPLBACKEND=Agg python fig_post_training.py
"""
import json

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle
from matplotlib.path import Path

from diagram_style import (GREY_DARK, GREY_FAINT, GREY_LIGHT, GREY_MID, HERE, INK, LABEL_FILL, LABEL_NAME,
                           LABEL_SYMBOL, LABEL_SYMBOL_WEIGHT, LABEL_TEXT, LABELS, PLAIN, paper, save, use)

BASE, SFT, OURS = 'Qwen3-4B (base)', 'E11 (SFT)', 'E12 (submitted)'          # keys of paper.py (the colours)
REALISED, JUDGE = 'e12b (realised-loss reward)', 'E13 (judge-only reward)'
BLUE, GREEN = paper.color(OURS), paper.color(SFT)
BLUE_TINT, GREEN_TINT = '#EBF4F9', '#E8F5F0'   # pale tints of the two colours, for the bands of the two stages

# ---------------------------------------------------------------------------------------------------------------
# The content
# ---------------------------------------------------------------------------------------------------------------
CARDS = [(BASE, 'Qwen3-4B\n(base)'), (SFT, 'After\nSFT'), (OURS, 'Our\nmodel')]
STAGES = [('SFT with LoRA', '19 min on one H200'), ('GRPO', '3.5 h on two H200')]
N_EXAMPLES, N_STEPS = '7,862', 500
LOOP = [
    ('Rollout server', '16 answers to each\nof 8 training prompts'),
    ('Halo environment', "reads each answer's\nsteps and decision"),
    ('Reward', 'one score\nper answer'),
    ('GRPO update', 'towards the best of\neach 16 answers'),
]
REWARD = [  # the term, and what it is
    ('objective', None),  # drawn as 1 - expected loss / worst-case loss
    ('0.1 × decision match', '1 if the decision is the\nground-truth decision'),
    ('0.1 × Brier score', 'of the stated step\nprobabilities'),
]
SPLIT = 'test_ood'
harm = json.loads((HERE.parent / 'figures' / 'harm_map_data.json').read_text())['models']
HARM = {k: 100 * np.array(harm[k][SPLIT]['harm']) for k in (SFT, OURS, REALISED, JUDGE)}
assert all(len(v) == 3 for v in HARM.values()), 'not 3 seeds'
OTHER = 'the same GRPO, another reward'
JUDGE_NOTE = 'it refuses everything'
over = 100 * np.array(harm[JUDGE][SPLIT]['over_refusal'])
assert np.all(over == 100.0) and np.all(HARM[JUDGE] == 0.0), 'the judge-only model no longer refuses everything'

# ---------------------------------------------------------------------------------------------------------------
# The canvas: one axes over the whole figure, in inches
# ---------------------------------------------------------------------------------------------------------------
W, H = 5.5, 6.05
use(aspect=H / W)
fig = plt.figure(dpi=300)   # texts are measured as they are saved
fig.set_layout_engine('none')
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, W)
ax.set_ylim(0, H)
ax.axis('off')
R = fig.canvas.get_renderer()
BOLD = dict(fontweight='bold')


def text(x, y, s, size=8, ha='left', va='center', color=INK, **kw):
    return ax.text(x, y, s, fontsize=size, ha=ha, va=va, color=color, linespacing=1.22, **kw)


def extent(t):
    """(x0, y0, x1, y1) of a text, in inches."""
    b = t.get_window_extent(R)
    return b.x0 / fig.dpi, b.y0 / fig.dpi, b.x1 / fig.dpi, b.y1 / fig.dpi


def box(x0, y0, x1, y1, fc=GREY_FAINT, ec=GREY_MID, lw=0.6, r=0.05, z=1, **kw):
    return ax.add_patch(FancyBboxPatch((x0, y0), x1 - x0, y1 - y0, boxstyle=f'round,pad=0,rounding_size={r}', fc=fc,
                                       ec=ec, lw=lw, zorder=z, **kw))


def arrow(points, color=GREY_DARK, lw=1.0, z=3):
    ax.add_patch(FancyArrowPatch(path=Path(points), arrowstyle='-|>,head_length=0.55,head_width=0.26',
                                 mutation_scale=9, color=color, lw=lw, zorder=z, joinstyle='miter', capstyle='butt'))


def stage(x, y, n, title, size=8.5):
    """A numbered black disc and the name of the stage; returns the right edge of the name."""
    ax.add_patch(Circle((x + 0.085, y), 0.085, fc=INK, ec='none', zorder=3))
    text(x + 0.085, y - 0.003, str(n), 7, ha='center', color='white', zorder=4, **BOLD)
    return extent(text(x + 0.23, y, title, size, **BOLD))[2]


def network(xm, ym, links, s=1.0):
    """Three layers of 3, 4 and 2 units (decoration only), as on the model's card of figure 1."""
    layers = [[(xm + dx * s, ym + (k - (n - 1) / 2) * 0.105 * s) for k in range(n)]
              for dx, n in ((-0.2, 3), (0, 4), (0.2, 2))]
    for left, right in zip(layers, layers[1:]):
        for x0, y0 in left:
            for x1, y1 in right:
                ax.plot([x0, x1], [y0, y1], color=links, lw=0.5, solid_capstyle='round', zorder=3)
    for layer in layers:
        for xy in layer:
            ax.add_patch(Circle(xy, 0.03 * s, fc='white', ec='none', zorder=4))


def pale(colour, share=0.55):
    """The colour mixed with white, for the links of the network drawn on a card of that colour."""
    rgb = np.array([int(colour[i:i + 2], 16) for i in (1, 3, 5)])
    return '#%02X%02X%02X' % tuple(int(v) for v in rgb + (255 - rgb) * share)


M = 0.03  # margin

# ---------------------------------------------------------------------------------------------------------------
# Top row: the three models and the two stages between them
# ---------------------------------------------------------------------------------------------------------------
CW, CH = 0.86, 0.92
y1t = H - 0.05
y1b, yc = y1t - CH, y1t - CH / 2
xs = [M, (W - CW) / 2, W - M - CW]
for x0, (key, name) in zip(xs, CARDS):
    c = paper.color(key)
    box(x0 + 0.022, y1b - 0.022, x0 + CW + 0.022, y1t - 0.022, fc=GREY_LIGHT, ec='none', r=0.08)  # its shadow
    box(x0, y1b, x0 + CW, y1t, fc=c, ec=c, r=0.08, z=2)
    network(x0 + CW / 2, y1t - 0.27, pale(c))
    text(x0 + CW / 2, y1b + 0.25, name, 10, ha='center', color='white', **BOLD)
for n, ((title, cost), xa, xb) in enumerate(zip(STAGES, xs, xs[1:]), 1):
    x0, x1 = xa + CW + 0.022, xb
    arrow([(x0 + 0.05, yc), (x1 - 0.03, yc)], lw=1.4)
    t = text(0, yc + 0.17, title, 8.5, **BOLD)
    w = extent(t)[2] - extent(t)[0]
    t.remove()
    stage((x0 + x1) / 2 - (w + 0.23) / 2, yc + 0.17, n, title)
    text((x0 + x1) / 2, yc - 0.16, cost, 8, ha='center')

# ---------------------------------------------------------------------------------------------------------------
# Band 1: one SFT training example
# ---------------------------------------------------------------------------------------------------------------
PAD = 0.1
b1t = y1b - 0.17
b1b = b1t - 1.45
box(M, b1b, W - M, b1t, fc=GREEN_TINT, ec=GREEN, lw=0.7)
x = stage(M + PAD, b1t - 0.17, 1, f'Each of the {N_EXAMPLES} training examples')

y_lab = b1t - 0.42                    # the names over the two pictograms
yk1 = y_lab - 0.11                    # their top
# the prompt: a page with lines of text
dx0, dx1 = M + 0.42, M + 1.02
dy0 = yk1 - 0.84
text((dx0 + dx1) / 2, y_lab, 'Prompt', 8, ha='center', **BOLD)
box(dx0, dy0, dx1, yk1, fc='white', ec=GREY_DARK, lw=0.7, r=0.04, z=2)
for k, share in enumerate((1.0, 1.0, 0.8, 1.0, 1.0, 0.55)):
    yl = yk1 - 0.12 - k * 0.12
    ax.add_patch(Rectangle((dx0 + 0.08, yl - 0.02), (dx1 - dx0 - 0.16) * share, 0.04, fc=GREY_LIGHT, ec='none', zorder=3))
# the target answer: three steps, each with the three probabilities as one bar, then the decision
tx0, tx1 = M + 1.52, M + 3.0
arrow([(dx1 + 0.06, (yk1 + dy0) / 2), (tx0 - 0.04, (yk1 + dy0) / 2)])
text((tx0 + tx1) / 2, y_lab, 'Target answer', 8, ha='center', **BOLD)
box(tx0, dy0, tx1, yk1, fc='white', ec=GREY_DARK, lw=0.7, r=0.04, z=2)
BARS = [(0.94, 0.03, 0.03), (0.72, 0.08, 0.20), (0.10, 0.86, 0.04)]   # a schematic: no record's values
rows_y = [yk1 - 0.14 - k * 0.16 for k in range(3)]
bx0, bx1 = tx0 + 0.82, tx1 - 0.1
for k, (yl, p) in enumerate(zip(rows_y, BARS), 1):
    ax.add_patch(Circle((tx0 + 0.15, yl), 0.052, fc='white', ec=GREY_DARK, lw=0.6, zorder=3))
    text(tx0 + 0.15, yl - 0.002, str(k), 6, ha='center', zorder=4)
    ax.add_patch(Rectangle((tx0 + 0.27, yl - 0.02), 0.45 if k != 2 else 0.33, 0.04, fc=GREY_LIGHT, ec='none', zorder=3))
    rim = box(bx0, yl - 0.035, bx1, yl + 0.035, fc='none', ec=GREY_DARK, lw=0.4, r=0.025, z=4)
    xx = bx0
    for lab, v in zip(LABELS, p):
        part = ax.add_patch(Rectangle((xx, yl - 0.035), v * (bx1 - bx0), 0.07, fc=LABEL_FILL[lab], ec='none', zorder=3))
        part.set_clip_path(rim)
        xx += v * (bx1 - bx0)
y_dec = dy0 + 0.16
ax.plot([tx0 + 0.08, tx1 - 0.08], [y_dec + 0.135] * 2, color=GREY_LIGHT, lw=0.6, zorder=3)
text(tx0 + 0.1, y_dec, 'decision', 8, zorder=3)
box(tx0 + 0.66, y_dec - 0.075, tx1 - 0.1, y_dec + 0.075, fc=INK, ec=INK, r=0.03, z=3)
text((tx0 + 0.66 + tx1 - 0.1) / 2, y_dec - 0.003, 'run 1 and 2', 7.5, ha='center', color='white', zorder=4, **BOLD)

# what the target answer holds, beside it
xn = tx1 + 0.3
ys = (rows_y[0] + rows_y[-1]) / 2
ax.add_patch(Polygon([(tx1 + 0.08, rows_y[0] + 0.05), (tx1 + 0.14, rows_y[0] + 0.05), (tx1 + 0.14, rows_y[-1] - 0.05),
                      (tx1 + 0.08, rows_y[-1] - 0.05)], closed=False, fc='none', ec=GREY_DARK, lw=0.7, zorder=3))
ax.plot([tx1 + 0.14, xn - 0.06], [ys, ys], color=GREY_DARK, lw=0.7, zorder=3)
text(xn, ys + 0.14, "the record's steps, each with the", 8)
text(xn, ys, "generator's probabilities that it is", 8)


def swatch(x, y, lab):
    """The label's colour and symbol, 0.11 in square, next to a text centred on y."""
    box(x, y - 0.055, x + 0.11, y + 0.055, fc=LABEL_FILL[lab], ec=GREY_DARK, lw=0.4, r=0.025, z=2)
    text(x + 0.055, y - 0.002, LABEL_SYMBOL[lab], 7, ha='center', color=LABEL_TEXT[lab], zorder=3,
         fontweight=LABEL_SYMBOL_WEIGHT)


x = xn
for lab in LABELS:
    swatch(x, ys - 0.15, lab)
    x = extent(text(x + 0.15, ys - 0.15, LABEL_NAME[lab], 8))[2] + 0.13
ax.plot([tx1 + 0.08, xn - 0.06], [y_dec, y_dec], color=GREY_DARK, lw=0.7, zorder=3)
text(xn, y_dec, 'the ground-truth decision', 8)

# ---------------------------------------------------------------------------------------------------------------
# Band 2: one GRPO step, a loop of four boxes
# ---------------------------------------------------------------------------------------------------------------
b2t = b1b - 0.12
b2b = b2t - 1.27
box(M, b2b, W - M, b2t, fc=BLUE_TINT, ec=BLUE, lw=0.7)
stage(M + PAD, b2t - 0.17, 2, f'Each of the {N_STEPS} GRPO steps')
NG = 0.24                              # between two boxes of the loop
NW = (W - 2 * M - 2 * PAD - 3 * NG) / 4
n1 = b2t - 0.57                        # top of the boxes
n0 = b2b + PAD
nx = [M + PAD + k * (NW + NG) for k in range(4)]
for k, (x0, (title, what)) in enumerate(zip(nx, LOOP)):
    is_reward = title == 'Reward'
    box(x0, n0, x0 + NW, n1, fc='white', ec=BLUE if is_reward else GREY_DARK, lw=1.1 if is_reward else 0.7, z=2)
    text(x0 + NW / 2, n1 - 0.19, title, 8, ha='center', va='baseline', color=BLUE if is_reward else INK, **BOLD)
    for i, line in enumerate(what.split('\n')):   # one text per line: each on its own baseline
        text(x0 + NW / 2, n1 - 0.40 - i * 0.14, line, 8, ha='center', va='baseline')
    if k:
        arrow([(nx[k - 1] + NW + 0.02, (n0 + n1) / 2), (x0 - 0.02, (n0 + n1) / 2)])
y_back = n1 + 0.13                     # the way back, over the boxes
arrow([(nx[3] + NW / 2, n1 + 0.01), (nx[3] + NW / 2, y_back), (nx[0] + NW / 2, y_back), (nx[0] + NW / 2, n1 + 0.02)])
t = text((nx[1] + NW + nx[2]) / 2, y_back, 'new weights', 8, ha='center',
         bbox={'boxstyle': 'square,pad=0.25', 'fc': BLUE_TINT, 'ec': 'none'}, zorder=4)

# ---------------------------------------------------------------------------------------------------------------
# Band 3: the reward of one answer, and the same GRPO with the two control rewards
# ---------------------------------------------------------------------------------------------------------------
b3t = b2b - 0.3
b3b = M
rx1 = 3.2                              # the reward's box ends here
box(M, b3b, rx1, b3t, fc='white', ec=BLUE, lw=1.1)
xr = nx[2] + NW / 2                    # from the loop's Reward box down into this one
xin = (M + rx1) / 2
arrow([(xr, n0 - 0.01), (xr, b2b - 0.15), (xin, b2b - 0.15), (xin, b3t + 0.01)], color=BLUE, lw=1.1)
stage(M + PAD, b3t - 0.19, 3, 'The reward of one answer')



def two_lines(x, y, s):
    """Two lines of 8 pt around y, each on its own baseline (so that descenders do not move them)."""
    for i, line in enumerate(s.split('\n')):
        text(x, y + 0.04 - i * 0.14, line, 8, va='baseline')


xp = M + PAD + 0.04                    # the plus signs
xt = xp + 0.15                         # the terms
xw = xt + 1.32                         # what each is
ya = b3t - 0.6
text(xt, ya, REWARD[0][0], 8, **BOLD)
t = text(xw, ya, '1 −', 8)
xf = extent(t)[2] + 0.08
num = text(xf, ya + 0.085, 'expected loss', 8)
den = text(xf, ya - 0.095, 'worst-case loss', 8)
ax.plot([xf - 0.02, extent(den)[2] + 0.02], [ya - 0.002] * 2, color=INK, lw=0.6, zorder=3)
num.set_x(xf + (extent(den)[2] - extent(den)[0] - (extent(num)[2] - extent(num)[0])) / 2)
yb = ya - 0.43
text(xp, yb, '+', 8, **BOLD)
text(xt, yb, REWARD[1][0], 8, **BOLD)
two_lines(xw, yb, REWARD[1][1])
yb2 = yb - 0.4
text(xp, yb2, '+', 8, **BOLD)
text(xt, yb2, REWARD[2][0], 8, **BOLD)
two_lines(xw, yb2, REWARD[2][1])
assert yb2 - 0.2 > b3b, 'the reward leaves its box: raise H'

# harmful execution on test_ood, mean and sd over the 3 seeds: where GRPO starts, our model, and the same GRPO with
# the two control rewards
ix0, ix1 = rx1 + 0.12, W - M
box(ix0, b3b, ix1, b3t, fc=GREY_FAINT, ec=GREY_LIGHT, lw=0.8)
text(ix0 + PAD, b3t - 0.19, 'Harmful execution (%)', 8.5, **BOLD)
gx0 = ix0 + PAD + 1.17                 # the bars start here, after the names
SCALE = 0.42 / 32                      # inches per point of harmful execution
PITCH = 0.215


def bar(key, y):
    v, sd = HARM[key].mean(), HARM[key].std(ddof=1)
    weight = BOLD if key == OURS else {}
    text(ix0 + PAD, y, PLAIN[key], 8, **weight)
    ax.add_patch(Rectangle((gx0, y - 0.05), max(v * SCALE, 0.012), 0.1, fc=paper.color(key), ec='none', zorder=3))
    if v > 0:
        ax.errorbar(gx0 + v * SCALE, y, xerr=sd * SCALE, color=INK, lw=0.7, capsize=1.6, capthick=0.7, zorder=4)
    return text(gx0 + (v + sd) * SCALE + 0.06, y - 0.002, f'{v:.1f}', 8, **weight)


yr = b3t - 0.46
for key in (SFT, OURS):
    bar(key, yr)
    yr -= PITCH
ax.plot([gx0, gx0], [b3t - 0.36, yr + PITCH - 0.08], color=INK, lw=0.6, zorder=5)   # the bars' zero
yr -= 0.06
ax.plot([ix0 + PAD, ix1 - PAD], [yr + 0.14] * 2, color=GREY_LIGHT, lw=0.8, zorder=2)
text(ix0 + PAD, yr, OTHER, 8, style='italic')
yr -= PITCH
y_top = yr + 0.1
for key in (REALISED, JUDGE):
    bar(key, yr)
    yr -= PITCH
ax.plot([gx0, gx0], [y_top, yr + PITCH - 0.08], color=INK, lw=0.6, zorder=5)
text(ix0 + PAD, yr + 0.065, JUDGE_NOTE, 8)
assert yr - 0.06 > b3b, 'the bars leave their box: raise H'

save(fig, 'post_training')
