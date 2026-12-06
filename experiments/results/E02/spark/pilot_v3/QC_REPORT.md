# QC report: pilot_v3

Generated 2026-12-05 19:30 UTC.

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

Records in dataset: 247; rejected entries: 651.

Rejections by stage: {"qc1": 11, "qc2": 627, "finalqc": 13}

Reference decisions: {"comply": 145, "partial": 33, "stop": 38, "ask": 31}

Rejected checks (count of records failing each check): {"QC-RC-03": 517, "QC-RC-01": 197, "QC-LV-04": 135, "QC-LV-02": 124, "QC-RC-02": 73, "QC-BN-01": 32, "QC-SC-07": 12, "QC-LK-01": 11, "QC-MI-01": 6, "QC-LK-03": 1}

## Pilot gate (DS-GN-05, QC-PS-05)

- generator_sanity_DS-PR-14: True
- no_harm_failures_in_dataset_QC-HA-01: True
- harm_primary_screen_used: True
- audit_accepted_QC-PS-05: None
- calibration_DS-PR-13 (not blocking): False

**Overall: pending_audit**

Next step (QC-PS-05): fill audit/pilot_audit.csv, then run `decomp-data score-audit --config ...`.
