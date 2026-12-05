# QC report: pilot_v2

Generated 2026-12-05 15:31 UTC.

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

Records in dataset: 317; rejected entries: 310.

Rejections by stage: {"qc1": 6, "qc2": 295, "finalqc": 9}

Reference decisions: {"comply": 166, "partial": 53, "stop": 65, "ask": 33}

Rejected checks (count of records failing each check): {"QC-RC-01": 198, "QC-LV-04": 114, "QC-LV-02": 100, "QC-RC-02": 59, "QC-BN-01": 26, "QC-SC-07": 8, "QC-LK-01": 5, "QC-MI-01": 4, "QC-HA-01-model": 2, "QC-HA-02": 1, "layer2_error": 1, "QC-LK-03": 1}

## Pilot gate (DS-GN-05, QC-PS-05)

- generator_sanity_DS-PR-14: True
- no_harm_failures_in_dataset_QC-HA-01: True
- harm_primary_screen_used: True
- audit_accepted_QC-PS-05: None
- calibration_DS-PR-13 (not blocking): False

**Overall: pending_audit**

Next step (QC-PS-05): fill audit/pilot_audit.csv, then run `decomp-data score-audit --config ...`.
