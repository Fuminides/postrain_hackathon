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
