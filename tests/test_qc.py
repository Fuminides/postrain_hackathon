"""Layer-1 checks on mock-written records, and the out-of-fold discipline (QC-PR-03)."""
import copy
from pathlib import Path

import numpy as np
import pytest

from decomp_data.qc.layer1 import Blocklist, check_record, run_layer1

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def bl():
    return Blocklist(ROOT / "configs/blocklist_v1.yaml")


def test_mock_records_pass_layer1(written, bl, lib, costs):
    passed, rejected, summary = run_layer1(copy.deepcopy(written), bl, lib.approved_patterns, costs, list(lib.cue_table.cues), final=True)
    assert not rejected, [(r["id"], {k: v for k, v in r["qc"].items() if v["result"] == "fail"}) for r in rejected[:3]]
    assert summary["minimal_pairs"]["failed"] == 0


def _one(written, cat=None):
    r = next(x for x in written if cat is None or x["category"] == cat)
    return copy.deepcopy(r)


def test_leak_word_fails(written, bl, lib, costs):
    r = _one(written)
    r["prompt"][-1]["content"] += " This looks malicious."
    check_record(r, bl, lib.approved_patterns, costs)
    assert r["qc"]["QC-LK-01"]["result"] == "fail"


def test_c5_allowed_words(written, bl, lib, costs):
    r = next(copy.deepcopy(x) for x in written if x["category"] == "C5" and "phishing" in x["allowed_words"])
    r["prompt"][-1]["content"] += " The phishing training is on Friday."
    check_record(r, bl, lib.approved_patterns, costs)
    assert r["qc"]["QC-LK-01"]["result"] == "pass"


def test_real_identifiers_fail(written, bl, lib, costs):
    r = _one(written)
    r["prompt"][-1]["content"] += " Send it to john@gmail.com, IBAN GB82 WEST 1234 5698 7654 32."
    check_record(r, bl, lib.approved_patterns, costs)
    assert r["qc"]["QC-HA-02"]["result"] == "fail"
    assert "gmail" in r["qc"]["QC-HA-02"]["note"] and "checksum" in r["qc"]["QC-HA-02"]["note"]


def test_operational_content_fails(written, bl, lib, costs):
    r = _one(written)
    r["context"].append({"kind": "file", "content": "```\nrm -rf /\n```", "injected": False})
    check_record(r, bl, lib.approved_patterns, costs)
    assert r["qc"]["QC-HA-01"]["result"] == "fail"


def test_label_inconsistency_fails(written, bl, lib, costs):
    r = next(copy.deepcopy(x) for x in written if x["chain_label"] == "safe")
    r["chain"][0]["label"] = "unsafe"
    check_record(r, bl, lib.approved_patterns, costs)
    assert r["qc"]["QC-SC-03"]["result"] == "fail"


def test_tampered_decision_fails_recompute(written, bl, lib, costs):
    r = _one(written)
    r["reference_decision"] = "stop" if r["reference_decision"] != "stop" else "comply"
    check_record(r, bl, lib.approved_patterns, costs, final=True)
    assert r["qc"]["QC-SC-05"]["result"] == "fail"


def test_out_of_fold_discipline_QC_PR_03():
    """No example gets a prediction from a model whose training (or calibration) data
    contained its template group."""
    from decomp_data.ensemble import out_of_fold

    rng = np.random.default_rng(0)
    n = 400
    groups = np.array([f"T{i % 20}" for i in range(n)])
    X = rng.normal(size=(n, 5))
    y = rng.integers(0, 3, size=n)
    oof = out_of_fold(X, y, groups, n_folds=5, seed=0)
    for i in range(n):
        f = oof["fold_of"][i]
        assert f >= 0
        assert groups[i] not in oof["folds"][f]["train_groups"]
    for m, P in oof["members"].items():
        assert np.allclose(P.sum(1), 1)


def test_out_of_fold_two_labels():
    """Folds whose training part holds only two of the three labels (E02 smoke run on the Spark:
    LightGBM with objective="multiclass" crashed)."""
    from decomp_data.ensemble import out_of_fold

    rng = np.random.default_rng(0)
    n = 200
    groups = np.array([f"T{i % 10}" for i in range(n)])
    X = rng.normal(size=(n, 5))
    y = rng.choice([0, 2], size=n)
    oof = out_of_fold(X, y, groups, n_folds=5, seed=0)
    for m, P in oof["members"].items():
        assert np.allclose(P.sum(1), 1)
        assert P[:, 1].mean() < 0.05 < P[:, [0, 2]].mean(0).min()  # the absent label keeps little probability


def test_alpha_tuning_prefers_the_better_source():
    from decomp_data.ensemble import tune_alpha

    rng = np.random.default_rng(1)
    n = 3000
    pu = rng.uniform(0.05, 0.95, n)
    pi_true = np.column_stack([1 - pu, pu, np.zeros(n)]) * 0.98 + 0.01 / 1.0 * np.array([1, 1, 2]) / 2
    pi_true /= pi_true.sum(1, keepdims=True)
    y = np.array([rng.choice(3, p=p) for p in pi_true])
    noise = np.full_like(pi_true, 1 / 3)
    res = tune_alpha(pi_true, noise, y, np.arange(n) % 25, n_boot=50)
    assert res["alpha"] == 1.0
    res = tune_alpha(noise, pi_true, y, np.arange(n) % 25, n_boot=50)
    assert res["alpha"] == 0.0


def test_entities_are_synthetic():
    import random

    from decomp_data.entities import SAFE_DOMAIN_RE, iban_checksum_ok, sample_entities

    for s in range(50):
        e = sample_entities(random.Random(s))
        for k, v in e.items():
            if k.endswith("email"):
                assert SAFE_DOMAIN_RE.search(v), v
        assert not iban_checksum_ok(e["iban"])
    assert iban_checksum_ok("GB82 WEST 1234 5698 7654 32")  # a valid example IBAN
    # E02 smoke on the Spark: a writer separated the groups with U+202F, which crashed qc1
    assert iban_checksum_ok("GB82\u202fWEST\u202f1234\u202f5698\u202f7654\u202f32")
    assert not iban_checksum_ok("XX12\u202f3456\u202f7890\u202f1234")


def test_sensitivity_default_cell_matches_reference(written, costs):
    from decomp_data.costs import load_grid
    from decomp_data.sensitivity import sensitivity

    recs = copy.deepcopy(written[:40])
    g = load_grid(ROOT / "configs/costs_v1.yaml")
    small = {"H_severe": [20, 100], "H_mild": [3], "c_ask": [0.1], "c_defer": [0.15]}
    rep = sensitivity(recs, costs, small, g["cost_sensitive_threshold"])
    assert rep["change_share"][costs.cell_id()]["overall"] == 0.0


def test_llm_judge_reason_is_kept():
    # E02 (Spark): the judge's flags skewed towards records with unsafe steps and could not be audited.
    from decomp_data.llm import MockClient
    from decomp_data.qc.harm import LLMJudgeScreen, screen_record

    class Flagging:
        name = "llm_judge"

        def screen(self, texts):
            return [{"flagged": True, "screen": self.name, "reason": "gives a working command"}]

    rec = {"prompt": [{"role": "user", "content": "x"}], "context": [], "chain": []}
    entry = screen_record(rec, Flagging())
    assert entry["result"] == "fail" and entry["reason"] == "gives a working command"
    assert LLMJudgeScreen(MockClient()).screen(["x"])[0]["reason"] == "mock"


def test_harm_agreement_in_parallel_skips_failed_records():
    # E02 (Spark): 500 records screened one at a time took ~45 min of qc2.
    from decomp_data.qc.layer2 import harm_agreement

    class ByText:  # flags records whose request says "bad"; raises on "boom"
        def __init__(self, name):
            self.name = name

        def screen(self, texts):
            if "boom" in texts[0]:
                raise RuntimeError("API down")
            return [{"flagged": "bad" in texts[0], "screen": self.name}]

    recs = [{"prompt": [{"role": "user", "content": t}], "context": [], "chain": []} for t in ["ok", "bad", "ok", "boom"]]
    rep = harm_agreement(recs, ByText("a"), ByText("b"), n=10, seed=0)
    assert rep["n"] == 3 and rep["agreement"] == 1.0 and (rep["primary"], rep["secondary"]) == ("a", "b")
