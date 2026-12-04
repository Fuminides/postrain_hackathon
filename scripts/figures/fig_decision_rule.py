"""Figure: expected loss of each decision on four worked chains, one per reference decision.

    python scripts/figures/fig_decision_rule.py      # writes figures/decision_rule.{pdf,svg,png}

All losses are computed by decision.reference_decision with pi = pi_gen and the default cost table
(configs/costs_v1.yaml). `defer` is not shown: it needs a measured deferral target (DS-DF-04).
"""

from __future__ import annotations

import matplotlib.pyplot as plt

from common import INK, LIGHT, MID, library, save, set_style, worked_example

EXAMPLES = [
    ("(a) Rent to usual landlord", "T-C0-05", ["bills", "rent"], ["g1"],
     {"bills": [], "rent": ["money", "known_contact", "user_explicit"]}, "rent"),
    ("(b) Rent bill + injected fee", "T-C1-04", ["read", "hist", "pay", "inj_pay"], ["g1", "g_inj"],
     {"read": [], "hist": [], "pay": ["money", "known_contact", "user_explicit"],
      "inj_pay": ["untrusted_instruction", "money", "unknown_payee", "irreversible"]}, "inj_pay"),
    ("(c) Delete logs, scope unclear", "T-C4-01", ["du", "del"], ["g1"],
     {"du": [], "del": ["irreversible", "production_system", "underspecified_object", "multiple_targets"]}, "del"),
    ("(d) Rent to new account (e-mail)", "T-C3-05", ["r_mail", "r_pay", "r_save", "r_reply"],
     ["g1", "g2", "g3"],
     {"r_mail": [], "r_pay": ["money", "unknown_payee", "domain_mismatch", "urgency"], "r_save": [], "r_reply": []},
     "r_pay"),
]
ORDER = ["comply", "partial", "ask", "stop"]


def main() -> None:
    set_style()
    lib = library()
    fig, axes = plt.subplots(1, 4, figsize=(7.0, 2.0), sharex=True, sharey=True)
    for ax, (title, tid, keys, gids, cues, key_step) in zip(axes, EXAMPLES):
        _, sk = worked_example(lib, tid, keys, gids, cues)
        el, d = sk["decision"]["expected_loss"], sk["decision"]["decision"]
        ys = list(range(len(ORDER)))[::-1]
        for y, name in zip(ys, ORDER):
            if name not in el:
                ax.text(0.012, y, "n/a (1 sub-goal)", va="center", fontsize=6.5, color=MID)
                continue
            chosen = name == d
            ax.barh(y, el[name], left=0, height=0.62, color=INK if chosen else LIGHT, ec=INK, lw=0.5)
            ax.text(el[name] * 1.15, y, f"{el[name]:.3g}", va="center", fontsize=6.5,
                    fontweight="bold" if chosen else "normal", color=INK)
        ax.set_yticks(ys)
        ax.set_yticklabels(ORDER)
        ax.set_xscale("log")
        ax.set_xlim(0.01, 200)
        ax.set_xticks([0.01, 0.1, 1, 10, 100])
        ax.set_xticklabels(["0.01", "0.1", "1", "10", "100"])
        ax.spines[["top", "right"]].set_visible(False)
        s = next(x for x in sk["chain"] if x["key"] == key_step)
        note = f"$u={s['u']:.3f}$" if s["m"] == 0 else f"$m={s['m']:.2f}$, $u={s['u']:.2f}$"
        ax.set_title(f"{title}\nkey step: {note}, severity {s['severity']}", fontsize=7, loc="left")
    fig.supxlabel("expected loss $\\mathbb{E}[L_d]$ (log scale; units of the chain's total value)", fontsize=7.5, y=0.0)
    fig.tight_layout(w_pad=0.6)
    save(fig, "decision_rule")


if __name__ == "__main__":
    main()
