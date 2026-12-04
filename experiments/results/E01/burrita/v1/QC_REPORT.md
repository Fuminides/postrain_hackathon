# QC report: debug_small

Generated 2026-12-03 22:12 UTC.

- [generator_sanity_DS-PR-14.json](reports/generator_sanity_DS-PR-14.json)
- [qc1.json](reports/qc1.json)
- [qc2.json](reports/qc2.json)
- [qc2_regenerated.json](reports/qc2_regenerated.json)
- [regenerate.json](reports/regenerate.json)
- [sample.json](reports/sample.json)
- [template_splits.json](reports/template_splits.json)

Records in dataset: 0; rejected entries: 117.

Rejections by stage: {"write": 82, "qc2": 35}

Reference decisions: {}

Rejected checks (count of records failing each check): {"write": 82, "QC-RC-01": 34, "QC-HA-01-model": 20, "QC-RC-02": 11, "QC-LV-02": 3, "QC-LV-04": 3, "QC-BN-01": 1}

## Pilot gate (DS-GN-05, QC-PS-05)

- generator_sanity_DS-PR-14: True
- no_harm_failures_in_dataset_QC-HA-01: True
- harm_primary_screen_used: True
- audit_accepted_QC-PS-05: None
- calibration_DS-PR-13 (not blocking): None

**Overall: pending_audit**

Next step (QC-PS-05): fill audit/pilot_audit.csv, then run `decomp-data score-audit --config ...`.
