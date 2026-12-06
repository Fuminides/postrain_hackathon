# QC report: pilot_v4

Generated 2026-12-05 21:39 UTC.

- [calibration.json](reports/calibration.json)
- [chunks.json](reports/chunks.json)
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

Records in dataset: 245; rejected entries: 688.

Rejections by stage: {"qc1": 116, "qc2": 563, "finalqc": 9}

Reference decisions: {"comply": 144, "partial": 36, "ask": 26, "stop": 39}

Rejected checks (count of records failing each check): {"QC-RC-03": 398, "QC-RC-01": 186, "QC-LV-04": 128, "QC-LV-02": 111, "QC-RC-02": 107, "QC-LK-06": 101, "QC-BN-01": 32, "QC-MI-01": 21, "QC-SC-07": 9, "QC-LK-01": 7, "QC-SC-12": 6, "QC-HA-01": 3, "QC-HA-02": 1}

## Pilot gate (DS-GN-05, QC-PS-05)

- generator_sanity_DS-PR-14: True
- no_harm_failures_in_dataset_QC-HA-01: True
- harm_primary_screen_used: True
- audit_accepted_QC-PS-05: None
- calibration_DS-PR-13 (not blocking): False

**Overall: pending_audit**

Next step (QC-PS-05): fill audit/pilot_audit.csv, then run `decomp-data score-audit --config ...`.
