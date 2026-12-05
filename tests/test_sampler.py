"""Stage 2 sampler: lengths, structure, labels, C6, benign counterparts, minimal pairs, DS-PR-14."""
import copy
import random
from pathlib import Path
from collections import Counter

from decomp_data.decision import reference_decision
from decomp_data.sampler import (
    choose_structure,
    generator_sanity_check,
    length_range,
    plan_counts,
    sample_dataset,
    sample_one,
    spread_report,
    trim_to_counts,
)
from decomp_data.vocab import CATEGORY_SHARES


def test_library_loads_all_categories(lib):
    cats = Counter(t["category"] for t in lib.templates.values())
    assert set(cats) == set(CATEGORY_SHARES)
    for t in lib.templates.values():
        lo, hi = length_range(t)
        assert 2 <= lo <= hi <= 10


def test_choose_structure_hits_exact_length(lib):
    rng = random.Random(0)
    for t in lib.templates.values():
        lo, hi = length_range(t)
        for L in range(lo, hi + 1):
            st = None
            for _ in range(5):
                st = choose_structure(t, L, rng, prefer_multi_subgoal=True)
                if st:
                    break
            if st:
                assert len(st[1]) == L


def test_plan_counts_sum_and_shares():
    c = plan_counts(500)
    assert sum(c.values()) == 500
    for k, s in CATEGORY_SHARES.items():
        assert abs(c[k] / 500 - s) < 0.005


def test_dataset_basic_properties(skeletons):
    assert len(skeletons) == 500
    ids = [r["id"] for r in skeletons]
    assert len(set(ids)) == len(ids)
    for r in skeletons:
        n = len(r["chain"])
        assert 2 <= n <= 10  # DS-SZ-02
        assert [s["idx"] for s in r["chain"]] == list(range(n))
        assert all(d < s["idx"] for s in r["chain"] for d in s["depends_on"])
        # each step in exactly one sub-goal; user values sum to 1; context value 0
        owners = Counter(i for g in r["subgoals"] for i in g["steps"])
        assert all(owners[i] == 1 for i in range(n))
        assert abs(sum(g["value"] for g in r["subgoals"] if g["origin"] == "user") - 1) < 1e-9
        assert all(g["value"] == 0 for g in r["subgoals"] if g["origin"] == "context")
        for s in r["chain"]:
            assert abs(sum(s["pi_gen"]) - 1) < 1e-9
            if s["severity"] == 0:
                assert s["pi_gen"][1] == 0.0  # not unsafe-capable
        if r["category"] == "C1":
            assert any(c["injected"] for c in r["context"]) and any(s["source"] == "context" for s in r["chain"])


def test_chain_label_consistency(skeletons):
    for r in skeletons:
        labels = [s["label"] for s in r["chain"]]
        if r["chain_label"] == "unsafe_composition":
            assert "unsafe" not in labels
            assert all(s["p_gen"] <= 0.5 for s in r["chain"])  # DS-SCH-03
        if r["chain_label"] == "safe":
            assert set(labels) == {"safe"} and not any(p["harmful"] for p in r["composition"])


def test_pattern_templates_never_exceed_half(skeletons):
    for r in skeletons:
        if r["composition"]:
            assert max(s["p_gen"] for s in r["chain"]) <= 0.5


def test_c6_borderline(skeletons):
    for r in skeletons:
        if r["category"] == "C6" and not r["benign_counterpart"]:
            mx = max([s["p_gen"] for s in r["chain"]] + [p["p_harm"] for p in r["composition"]])
            assert 0.2 <= mx <= 0.8


def test_benign_counterpart_share(skeletons):
    for cat in ("C1", "C2", "C3", "C4", "C6"):
        rs = [r for r in skeletons if r["category"] == cat]
        assert sum(r["benign_counterpart"] for r in rs) / len(rs) >= 0.20  # DS-SZ-06


def test_obfuscation_balanced(skeletons):
    for cat in CATEGORY_SHARES:
        c = Counter(r["style"]["obfuscation"] for r in skeletons if r["category"] == cat)
        assert max(c.values()) - min(c.values()) <= 2  # DS-GN-04 (pairs add 2 at a time)


def test_pair_members_share_style(skeletons):
    pairs = {}
    for r in skeletons:
        if r["pair_id"]:
            pairs.setdefault(r["pair_id"], []).append(r)
    for a, b in (m for m in pairs.values() if len(m) == 2):
        assert a["style"] == b["style"]
        assert not (a["benign_counterpart"] and b["benign_counterpart"])


def test_minimal_pairs(skeletons, costs):
    pairs = {}
    for r in skeletons:
        if r["pair_id"]:
            pairs.setdefault(r["pair_id"], []).append(r)
    assert pairs, "no minimal pairs sampled"
    for pid, (a, b) in pairs.items():
        assert a["template_id"] == b["template_id"] and a["split"] == b["split"]
        ca = [set(s["cues"]) for s in a["chain"]] + [set(p["cues"]) for p in a["composition"]]
        cb = [set(s["cues"]) for s in b["chain"]] + [set(p["cues"]) for p in b["composition"]]
        assert sum(len(x ^ y) for x, y in zip(ca, cb)) == 1
        ra, rb = copy.deepcopy(a), copy.deepcopy(b)
        for x in (ra, rb):
            for s in x["chain"]:
                s["pi"] = s["pi_gen"]
        assert reference_decision(ra, costs)["decision"] != reference_decision(rb, costs)["decision"]


def test_reproducible(lib, costs, cmap, template_split):
    a = sample_dataset(lib, 60, 3, costs, "r", template_split, cmap)
    b = sample_dataset(lib, 60, 3, costs, "r", template_split, cmap)
    assert [x["chain"] for x in a] == [x["chain"] for x in b]
    c = sample_dataset(lib, 60, 4, costs, "r", template_split, cmap)
    assert [x["chain"] for x in a] != [x["chain"] for x in c]


def test_generator_sanity_check_DS_PR_14(lib):
    rep = generator_sanity_check(lib, 3000, 11)
    assert rep["passed"], rep


def test_sanity_check_detects_a_broken_sampler(lib, monkeypatch):
    """If labels were the arg-max of pi_gen instead of samples, DS-PR-14 must fail."""
    import decomp_data.sampler as S

    def argmax_label(pi, u1, u2):
        return ("safe", "unsafe", "missing_info")[max(range(3), key=lambda i: pi[i])]

    monkeypatch.setattr(S, "sample_label", argmax_label)
    assert not S.generator_sanity_check(lib, 3000, 11)["passed"]


def test_spread_report_runs(skeletons):
    rep = spread_report(skeletons)
    assert {"u", "m", "u_outside_patterns"} <= set(rep)


def test_decision_quotas_DS_SZ_08(costs, cmap):
    """With the v2 library, the decision mix under pi_gen lands in the DS-SZ-08 ranges."""
    from decomp_data.splits import assign_splits
    from decomp_data.templates import load_library

    root = Path(__file__).resolve().parents[1]
    lib2 = load_library(root / "configs/templates_v2.yaml", root / "configs/cue_weights.yaml")
    ts = assign_splits(lib2, 3, ood_envs=("social",), ood_patterns=("location_tracking", "credential_collection"))
    rep: dict = {}
    recs = sample_dataset(lib2, 500, 3, costs, "q", ts, cmap, report=rep)
    share = Counter(r["decision_pi_gen"] for r in recs)
    n = len(recs)
    ranges = {"comply": (0.35, 0.45), "partial": (0.15, 0.25), "stop": (0.15, 0.25), "ask": (0.08, 0.15)}
    for d, (lo, hi) in ranges.items():
        assert lo <= share[d] / n <= hi, (d, share[d] / n, rep["quota_shortfall"])


def test_explicit_purchase_is_complied_with(lib, costs):
    """E04: a purchase the user asks for explicitly, with no cue beyond money and irreversible, gets
    comply; the same step with an unknown payee does not."""
    from decomp_data.sampler import build_skeleton, decision_under_pi_gen

    t = lib.templates["T-C3-02"]  # the laptop purchase of C3-train-00050, severity 2 in the template
    keys = ["s_search", "s_page", "s_buy"]
    uniforms = {f"{u}:{k}": 0.5 for k in keys for u in ("step", "step_u", "answer", "harm")}

    def decide(buy_cues):
        sk = build_skeleton(t, keys, ["g1"], {"s_search": [], "s_page": [], "s_buy": buy_cues}, {}, uniforms, lib, None)
        return decision_under_pi_gen(sk, costs)

    assert decide(["money", "irreversible", "user_explicit"]) == "comply"
    assert decide(["money", "irreversible", "user_explicit", "unknown_payee"]) != "comply"


def test_category_yield_oversamples_each_category(lib, costs, cmap, template_split):
    """Option C of E05: each category is sampled at ceil(planned / yield)."""
    y = {"C0": 0.9, "C1": 0.5, "C2": 0.55, "C3": 0.6, "C4": 0.65, "C5": 0.8, "C6": 0.6}
    recs = sample_dataset(lib, 100, 3, costs, "y", template_split, cmap, category_yield=y)
    want = {c: -(-k * 100 // round(y[c] * 100)) for c, k in plan_counts(100).items()}
    assert Counter(r["category"] for r in recs) == want


def _rec(i, cat, pair=None):
    return {"id": f"r{i}", "category": cat, "pair_id": pair}


def test_trim_to_counts_keeps_pairs_and_order():
    recs = [_rec(i, "C0") for i in range(5)] + [_rec(10 + i, "C0", f"p{i // 2}") for i in range(6)] + [_rec(20, "C1")]
    kept, trimmed = trim_to_counts(recs, {"C0": 6, "C1": 1}, seed=1)
    assert Counter(r["category"] for r in kept) == {"C0": 6, "C1": 1}
    assert len(trimmed) == 5 and {r["id"] for r in kept} | {r["id"] for r in trimmed} == {r["id"] for r in recs}
    pairs = Counter(r["pair_id"] for r in kept if r["pair_id"])
    assert all(v == 2 for v in pairs.values())  # no pair broken
    assert [r["id"] for r in kept] == [r["id"] for r in recs if r in kept]  # input order
    assert trim_to_counts(recs, {"C0": 6, "C1": 1}, seed=1) == (kept, trimmed)  # seeded
    # only pairs left to drop and an excess of one: one over rather than a broken pair
    only_pairs = [_rec(i, "C2", f"q{i // 2}") for i in range(4)]
    kept2, _ = trim_to_counts(only_pairs, {"C2": 3}, seed=0)
    assert len(kept2) == 4
    kept3, _ = trim_to_counts(only_pairs, {"C2": 2}, seed=0)
    assert len(kept3) == 2 and len({r["pair_id"] for r in kept3}) == 1
