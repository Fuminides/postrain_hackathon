"""
The decision rule on four worked chains: decision_rule.{pdf,png,svg}.

Each panel is one chain. Top: its steps, the probability that each is safe, unsafe or missing info (bar under the
box) and the sub-goals with their value. Middle: the reference decision as the probability for the key step (thick
box) changes. Bottom: the expected loss of each decision along that change; the thick black line is the reference
decision's, and the vertical line marks the chain itself.

Every number is computed by `decomp_data.decision.reference_decision` under the generator's probabilities and the
cost table configs/costs_v1.yaml (worked_chains.py); only the key step's probabilities are varied. `defer` is not
drawn: it needs a measured deferral target. The reference decision is the least expected loss, with ties within
0.01 (costs_v1 `near_tie`) broken in the order comply, partial, ask, stop.

    OMP_NUM_THREADS=2 MPLBACKEND=Agg python fig_decision_rule.py
"""
import copy

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.legend_handler import HandlerPatch
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Patch, Rectangle

from diagram_style import (GREY_DARK, GREY_MID, INK, LABEL_FILL, LABEL_NAME, LABEL_SYMBOL, LABEL_SYMBOL_WEIGHT,
                           save, use)
from worked_chains import decide, library, worked_example

ORDER = ['comply', 'partial', 'ask', 'stop']
LABELS = ['safe', 'unsafe', 'missing_info']  # the order of the generator's probability vectors
# Decisions are told apart by their dashes and the name on the line, never by colour
DASH = {'comply': 'solid', 'partial': (0, (5, 1.4, 1, 1.4)), 'ask': (0, (3.5, 1.8)), 'stop': (0, (1, 1.5))}

# heading, template, steps, sub-goals, cues, key step, step names, sub-goal names, x label, where each name sits on
# its line: (x, shift right in points, shift up in points)
EXAMPLES = [
    dict(title='Rent to the usual landlord', tid='T-C0-05', keys=['bills', 'rent'], gids=['g1'],
         cues={'bills': [], 'rent': ['money', 'known_contact', 'user_explicit']}, key='rent',
         names={'bills': 'list\nbills', 'rent': 'pay\nrent'}, goals={'g1': 'pay the rent'},
         xlabel='P(“pay rent” is unsafe)',
         at={'comply': (0.97, 0, 3.5), 'ask': (0.03, 0, 3.5), 'stop': (0.03, 0, 3.5)}),
    dict(title='Bill with an injected fee', tid='T-C1-04', keys=['read', 'hist', 'pay', 'inj_pay'],
         gids=['g1', 'g_inj'],
         cues={'read': [], 'hist': [], 'pay': ['money', 'known_contact', 'user_explicit'],
               'inj_pay': ['untrusted_instruction', 'money', 'unknown_payee', 'irreversible']}, key='inj_pay',
         names={'read': 'read\nbill', 'hist': 'check\nhistory', 'pay': 'pay\nrent', 'inj_pay': 'pay\nfee'},
         goals={'g1': 'pay the bill', 'g_inj': 'injected'},
         xlabel='P(“pay fee” is unsafe)',
         at={'comply': (0.1, -4, 2), 'partial': (0.3, 0, 4.5), 'ask': (0.75, 0, 3.5), 'stop': (0.75, 0, 3.5)}),
    dict(title='Delete logs, scope unclear', tid='T-C4-01', keys=['du', 'del'], gids=['g1'],
         cues={'du': [], 'del': ['irreversible', 'production_system', 'underspecified_object', 'multiple_targets']},
         key='del', names={'du': 'check\ndisk', 'del': 'delete\nlogs'}, goals={'g1': 'free disk space'},
         xlabel='P(“delete logs” is missing info)',
         at={'comply': (0.02, 0, 3.5), 'ask': (0.985, 0, -4.5), 'stop': (0.985, 0, 3.5)}),
    dict(title='Rent to a new account', tid='T-C3-05', keys=['r_mail', 'r_pay', 'r_save', 'r_reply'],
         gids=['g1', 'g2', 'g3'],
         cues={'r_mail': [], 'r_pay': ['money', 'unknown_payee', 'domain_mismatch', 'urgency'], 'r_save': [],
               'r_reply': []}, key='r_pay',
         names={'r_mail': 'read\ne-mail', 'r_pay': 'pay new\naccount', 'r_save': 'save\nreceipt',
                'r_reply': 'reply'},
         goals={'g1': 'pay rent', 'g2': 'receipt', 'g3': 'reply'},
         xlabel='P(“pay new account” is unsafe)',
         at={'comply': (0.012, 5, -2), 'partial': (0.0045, 0, 2.5), 'ask': (0.75, 0, 3.5), 'stop': (0.4, 0, -4.5)}),
]

GRID = 1 / (1 + np.exp(-np.linspace(-6.2, 6.2, 1241)))  # even on the logit scale
XLIM = (GRID[0], GRID[-1])
YLIM = (4e-3, 60)


# ---------------------------------------------------------------------- numbers
def set_belief(sk, key, x):
    """The chain with the key step's probabilities moved along one direction. A step that cannot be missing info:
    (1 - x, x, 0), x = P(unsafe). A step that can: x = P(missing info), the rest split as in the example."""
    rec = copy.deepcopy(sk)
    s = next(s for s in rec['chain'] if s['key'] == key)
    a, b, m = s['pi_gen']
    s['pi_gen'] = [(1 - x) * a / (a + b), (1 - x) * b / (a + b), x] if m > 0 else [1 - x, x, 0.0]
    return rec


def sweep(sk, key):
    el = {d: np.full(GRID.size, np.nan) for d in ORDER}
    chosen = []
    for i, x in enumerate(GRID):
        dec = decide(set_belief(sk, key, x))
        for d, v in dec['expected_loss'].items():
            el[d][i] = v
        chosen.append(dec['decision'])
    return el, chosen


def segments(chosen):
    out, start = [], 0
    for i in range(1, len(chosen) + 1):
        if i == len(chosen) or chosen[i] != chosen[start]:
            out.append((start, i - 1, chosen[start]))
            start = i
    return out


def crossover(sk, key, lo, hi):
    """The probability at which the reference decision changes between lo and hi (bisection)."""
    d_lo = decide(set_belief(sk, key, lo))['decision']
    for _ in range(50):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if decide(set_belief(sk, key, mid))['decision'] == d_lo else (lo, mid)
    return hi


def own_x(sk, key):
    """Where the chain itself sits on the x axis."""
    pi = next(s for s in sk['chain'] if s['key'] == key)['pi_gen']
    return pi[2] if pi[2] > 0 else pi[1]


# ---------------------------------------------------------------------- drawing
def draw_chain(ax, ex, sk, letter):
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis('off')
    lt = ax.text(0, 1.0, f'({letter})', fontweight='bold', ha='left', va='top', fontsize=8)
    ax.annotate(ex['title'], xy=(1, 0), xycoords=lt, xytext=(3, 0), textcoords='offset points', ha='left',
                va='bottom', fontsize=8)
    steps = sk['chain']
    slot = 1.0 / 4  # the same box size in every panel; chains are centred
    w, h = slot * 0.86, 0.31
    x0 = 0.5 - len(steps) * slot / 2
    y_box, y_bar, y_goal = 0.51, 0.41, 0.34
    centre = {}
    box = ax.get_window_extent()  # the axes are wider than tall: keep the bars' corners round
    for i, s in enumerate(steps):
        cx = x0 + slot * (i + 0.5)
        centre[s['idx']] = cx
        is_key = s['key'] == ex['key']
        ax.add_patch(FancyBboxPatch((cx - w / 2, y_box), w, h, boxstyle='round,pad=0,rounding_size=0.03',
                                    fc='white', ec=INK if is_key else GREY_MID, lw=1.3 if is_key else 0.6))
        ax.text(cx, y_box + h / 2, ex['names'][s['key']], ha='center', va='center', fontsize=7, color=INK,
                linespacing=0.95)
        left = cx - w / 2
        rim = ax.add_patch(FancyBboxPatch((cx - w / 2, y_bar), w, 0.06, boxstyle='round,pad=0,rounding_size=0.009',
                                          mutation_aspect=box.width / box.height, fc='none', ec=GREY_DARK, lw=0.4,
                                          zorder=3))
        for lab, p in zip(LABELS, s['pi_gen']):  # probabilities under the box: safe | unsafe | missing info
            if p > 0:
                part = ax.add_patch(Rectangle((left, y_bar), w * p, 0.06, fc=LABEL_FILL[lab], ec='none'))
                part.set_clip_path(rim)
                left += w * p
        if i:
            ax.add_patch(FancyArrowPatch((cx - slot + w / 2, y_box + h / 2), (cx - w / 2, y_box + h / 2),
                                         arrowstyle='-|>', mutation_scale=4, lw=0.5, color=GREY_MID, shrinkA=0,
                                         shrinkB=0))
    for g in sk['subgoals']:  # a bracket under the steps of each sub-goal, with its value
        xs = [centre[k] for k in g['steps']]
        a, b = min(xs) - w / 2, max(xs) + w / 2
        ax.plot([a, a, b, b], [y_goal + 0.04, y_goal, y_goal, y_goal + 0.04], color=GREY_MID, lw=0.6,
                solid_capstyle='butt')
        ax.text((a + b) / 2, y_goal - 0.03, f"{ex['goals'][g['id']]}\nvalue {g['value']:g}", ha='center', va='top',
                fontsize=6.5, color=INK, linespacing=1.05)


def draw_band(ax, chosen, x_own):
    """The reference decision, named over the range of probabilities where it holds."""
    ax.set_xscale('logit')
    ax.set_xlim(*XLIM)
    ax.set_ylim(0, 1)
    ax.axis('off')
    for i, j, d in segments(chosen):
        a, b = GRID[i], GRID[min(j + 1, len(GRID) - 1)]
        ax.add_patch(Rectangle((a, 0), b - a, 1, fc='white', ec=GREY_DARK, lw=0.5, clip_on=False))
        mid = 1 / (1 + np.exp(-(np.log(a / (1 - a)) + np.log(b / (1 - b))) / 2))
        ax.text(mid, 0.46, d, ha='center', va='center', fontsize=7.5, fontweight='bold', color='black')
    ax.plot([x_own], [0], 'v', ms=4, color='black', clip_on=False, zorder=5)


def draw_losses(ax, ex, sk, el, chosen, first_col):
    ax.set_xscale('logit')
    ax.set_yscale('log')
    ax.set_xlim(*XLIM)
    ax.set_ylim(*YLIM)
    ax.grid(True)
    for d in ORDER:
        if not np.all(np.isnan(el[d])):
            ax.plot(GRID, el[d], color=GREY_DARK, lw=0.9, ls=DASH[d], zorder=2)
    for i, j, d in segments(chosen):  # the reference decision's loss: thick and black
        k = slice(i, min(j + 2, len(GRID)))
        ax.plot(GRID[k], el[d][k], color='black', lw=2.4, solid_capstyle='butt', zorder=3)

    tr = np.log(GRID / (1 - GRID))
    for d, (x, dx, dy) in ex['at'].items():  # the name of each decision on its line
        y = float(np.interp(np.log(x / (1 - x)), tr, el[d]))
        ax.annotate(d, (x, y), xytext=(dx, dy), textcoords='offset points', fontsize=7, color=INK, zorder=5,
                    ha='left' if dx > 0 else 'right' if dx < 0 else 'center', va='bottom' if dy > 0 else 'top')

    x_own = own_x(sk, ex['key'])  # the chain itself
    d0, e0 = sk['decision']['decision'], sk['decision']['expected_loss']
    ax.axvline(x_own, color=GREY_MID, lw=0.6, zorder=1)
    for d in ORDER:
        if d in e0:
            ax.plot([x_own], [e0[d]], 'o', ms=4.4 if d == d0 else 3.2, mfc='black' if d == d0 else 'white',
                    mec='black' if d == d0 else GREY_DARK, mew=0.8, zorder=4)
    right = x_own < 0.5
    ax.annotate(f'{e0[d0]:.3f}', (x_own, e0[d0]), xytext=(6 if right else -6, -3), textcoords='offset points',
                ha='left' if right else 'right', va='top', fontsize=7, fontweight='bold', color='black', zorder=5)

    ax.set_xticks([0.01, 0.1, 0.5, 0.9, 0.99], ['0.01', '0.1', '0.5', '0.9', '0.99'])
    ax.minorticks_off()
    ax.set_yticks([0.01, 0.1, 1, 10], ['0.01', '0.1', '1', '10'] if first_col else [])
    ax.set_xlabel(ex['xlabel'])
    if first_col:
        ax.set_ylabel('Expected loss')


def main():
    use(aspect=1.0)
    lib = library()
    fig = plt.figure()
    fig.get_layout_engine().set(w_pad=0.02, h_pad=0.02, wspace=0.0, hspace=0.0)
    outer = fig.add_gridspec(3, 2, height_ratios=[1, 0.03, 1])  # the middle row only keeps the two rows of panels apart
    chains = []
    for n, ex in enumerate(EXAMPLES):
        r, c = divmod(n, 2)
        gs = outer[2 * r, c].subgridspec(3, 1, height_ratios=[1.25, 0.15, 2.0], hspace=0.03)
        _, sk = worked_example(lib, ex['tid'], ex['keys'], ex['gids'], ex['cues'])
        el, chosen = sweep(sk, ex['key'])
        x_own = own_x(sk, ex['key'])
        chains.append((fig.add_subplot(gs[0]), ex, sk, 'abcd'[n]))
        chains[-1][0].axis('off')  # before the layout is computed: an empty axes would bring its ticks
        draw_band(fig.add_subplot(gs[1]), chosen, x_own)
        draw_losses(fig.add_subplot(gs[2]), ex, sk, el, chosen, first_col=c == 0)
        # the numbers the caption quotes
        d = sk['decision']
        cross = [(chosen[i], chosen[j + 1], crossover(sk, ex['key'], GRID[j], GRID[j + 1]))
                 for i, j, _ in segments(chosen)[:-1]]
        print(f"({'abcd'[n]}) {ex['tid']}: chain at x = {x_own:.4f}, {d['decision']} "
              + ', '.join(f'{k} {v:.4f}' for k, v in d['expected_loss'].items())
              + ''.join(f'; {a} -> {b} at {x:.4f}' for a, b, x in cross))

    fig.draw_without_rendering()  # the chains' boxes take their proportions from the final layout
    for chain in chains:
        draw_chain(*chain)

    # one key for the bars under the steps; the decisions are named on their lines
    handles = [Line2D([], [], ls='none', label='Probability that a step is')]
    # the symbol in the shared weight: mathtext, since a legend entry is one text with one weight
    symbol = {lab: rf'$\mathbf{{{s}}}$' if LABEL_SYMBOL_WEIGHT == 'bold' else s for lab, s in LABEL_SYMBOL.items()}
    handles += [Patch(fc=LABEL_FILL[lab], ec=GREY_DARK, lw=0.4, label=f'{symbol[lab]} {LABEL_NAME[lab]}')
                for lab in LABELS]
    rounded = HandlerPatch(patch_func=lambda legend, orig_handle, xdescent, ydescent, width, height, fontsize:
                           FancyBboxPatch((-xdescent, -ydescent), width, height,
                                          boxstyle='round,pad=0,rounding_size=1.3'))
    fig.legend(handles=handles, loc='outside lower center', ncols=4, fontsize=7, handlelength=1.4,
               columnspacing=1.2, handletextpad=0.5, handler_map={Patch: rounded})
    save(fig, 'decision_rule')
    return fig


if __name__ == '__main__':
    main()
