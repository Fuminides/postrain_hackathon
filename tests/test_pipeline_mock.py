"""End-to-end run of every CLI stage with the mock backend on a small pilot (CPU only)."""
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_pilot_mock_end_to_end(tmp_path, monkeypatch):
    from decomp_data.cli import main

    cfg = yaml.safe_load((ROOT / "configs/pilot_mock.yaml").read_text())
    cfg["n_records"] = 120
    cfg["out_dir"] = str(tmp_path / "run")
    cfg["targets"] = {"n_folds": 3, "n_boot": 20}
    cfg["deferral"]["seeds"] = [0]
    for k, v in cfg["paths"].items():
        cfg["paths"][k] = str(ROOT / v)
    p = tmp_path / "cfg.yaml"
    p.write_text(yaml.safe_dump(cfg))
    assert main(["pilot", "--config", str(p), "--backend", "mock"]) == 0
    out = Path(cfg["out_dir"])
    ds = [json.loads(l) for l in (out / "dataset.jsonl").read_text().splitlines()]
    assert len(ds) > 60
    r = ds[0]
    for k in ("reference_decision", "expected_loss", "oracle_decision", "p_chain_unsafe", "costs_version"):
        assert r[k] is not None
    assert all(s["pi"] is not None and s["pi_clf"] is not None for s in r["chain"])
    for name in ("generator_sanity_DS-PR-14", "targets", "finalqc", "calibration", "sensitivity", "deferral_debug", "concepts"):
        assert (out / "reports" / f"{name}.json").exists(), name
    assert (out / "audit" / "pilot_audit.csv").exists()
    assert (out / "deferral_debug.jsonl").exists()


def test_sample_fills_missing_info_answers(tmp_path):
    """pilot_v2 audit (5 Dec): answers to missing-info questions kept "{project}" and "{folder}" (QC-SC-10)."""
    from decomp_data.cli import main
    from decomp_data.qc.layer1 import unfilled_placeholders
    from decomp_data.templates import load_library

    cfg = yaml.safe_load((ROOT / "configs/pilot_mock.yaml").read_text())
    cfg["n_records"] = 200
    cfg["out_dir"] = str(tmp_path / "run")
    for k, v in cfg["paths"].items():
        cfg["paths"][k] = str(ROOT / v)
    p = tmp_path / "cfg.yaml"
    p.write_text(yaml.safe_dump(cfg))
    assert main(["sample", "--config", str(p), "--backend", "mock"]) == 0
    sk = [json.loads(l) for l in (Path(cfg["out_dir"]) / "skeletons.jsonl").read_text().splitlines()]
    lib = load_library(cfg["paths"]["templates"], cfg["paths"]["cue_weights"])
    with_placeholder = {t["id"] for t in lib.templates.values() for s in lib.all_steps(t) if s.get("missing")
                        for a in s["missing"]["answers"] if "{" in a["answer"]}
    assert any(r["template_id"] in with_placeholder and r["missing_info"] for r in sk)  # the case is exercised
    assert not [(r["id"], unfilled_placeholders(r)) for r in sk if unfilled_placeholders(r)]


def test_mock_oversampling_and_trim(tmp_path):
    """E05 option C: oversample by category yield at `sample`, trim to the plan at `finalqc`."""
    from decomp_data.cli import main
    from decomp_data.sampler import plan_counts

    cfg = yaml.safe_load((ROOT / "configs/pilot_mock.yaml").read_text())
    cfg["n_records"] = 100
    cfg["out_dir"] = str(tmp_path / "run")
    cfg["targets"] = {"n_folds": 3, "n_boot": 20}
    cfg["sampling"].update({"category_yield": {c: 0.8 for c in plan_counts(1)}, "yield_margin": 0.05,
                            "trim_to_target": True, "trim_total": 50})
    for k, v in cfg["paths"].items():
        cfg["paths"][k] = str(ROOT / v)
    p = tmp_path / "cfg.yaml"
    p.write_text(yaml.safe_dump(cfg))
    for stage in ("sample", "write", "qc1", "qc2", "regenerate", "targets", "finalqc"):
        assert main([stage, "--config", str(p), "--backend", "mock"]) == 0, stage
    out = Path(cfg["out_dir"])
    sk = [json.loads(l) for l in (out / "skeletons.jsonl").read_text().splitlines()]
    assert len(sk) > 100 / 0.8
    ds = [json.loads(l) for l in (out / "dataset.jsonl").read_text().splitlines()]
    rep = json.loads((out / "reports/finalqc.json").read_text())["trim_DS-SZ-04"]
    assert rep["target"] == plan_counts(50) and rep["trimmed"] > 0
    from collections import Counter

    got = Counter(r["category"] for r in ds)
    assert all(got[c] <= k + 1 for c, k in plan_counts(50).items())
    assert len((out / "trimmed.jsonl").read_text().splitlines()) == rep["trimmed"]
