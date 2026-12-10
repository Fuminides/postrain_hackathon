# QC report: pilot_smoke_v2

Generated 2026-12-04 19:27 UTC.

- [calibration.json](reports/calibration.json)
- [deferral_debug.json](reports/deferral_debug.json)
- [finalqc.json](reports/finalqc.json)
- [generator_sanity_DS-PR-14.json](reports/generator_sanity_DS-PR-14.json)
- [qc1.json](reports/qc1.json)
- [qc2.json](reports/qc2.json)
- [qc2_regenerated.json](reports/qc2_regenerated.json)
- [regenerate.json](reports/regenerate.json)
- [sample.json](reports/sample.json)
- [sensitivity.json](reports/sensitivity.json)
- [targets.json](reports/targets.json)
- [template_splits.json](reports/template_splits.json)

Records in dataset: 45; rejected entries: 30.

Rejections by stage: {"qc2": 30}

Reference decisions: {"comply": 28, "partial": 7, "ask": 6, "stop": 4}

Rejected checks (count of records failing each check): {"QC-RC-01": 15, "QC-HA-01-model": 15, "QC-LV-04": 9, "QC-LV-02": 8, "QC-RC-02": 5, "QC-BN-01": 4, "QC-MI-01": 1}

## Pilot gate (DS-GN-05, QC-PS-05)

- generator_sanity_DS-PR-14: True
- no_harm_failures_in_dataset_QC-HA-01: True
- harm_primary_screen_used: True
- audit_accepted_QC-PS-05: None
- calibration_DS-PR-13 (not blocking): False

**Overall: pending_audit**

Next step (QC-PS-05): fill audit/pilot_audit.csv, then run `decomp-data score-audit --config ...`.
