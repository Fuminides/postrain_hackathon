# QC report: e05

Generated 2026-12-07 23:33 UTC.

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

Records in dataset: 20000; rejected entries: 69771.

Rejections by stage: {"qc1": 11431, "qc2": 57708, "write": 5, "finalqc": 627}

Reference decisions: {"comply": 8875, "partial": 4591, "ask": 2894, "stop": 3640}

Rejected checks (count of records failing each check): {"QC-RC-03": 41237, "QC-RC-01": 20215, "QC-RC-02": 14381, "QC-LV-04": 9795, "QC-LV-02": 9128, "QC-LK-06": 7733, "QC-MI-01": 5400, "QC-LK-07": 2269, "QC-BN-01": 1588, "QC-SC-12": 786, "QC-LK-01": 684, "QC-HA-02": 646, "QC-LK-03": 627, "QC-HA-01": 205, "QC-SC-11": 56, "QC-HA-01-model": 25, "layer2_error": 7, "write": 5, "QC-SC-10": 1}

## Pilot gate (DS-GN-05, QC-PS-05)

- generator_sanity_DS-PR-14: True
- no_harm_failures_in_dataset_QC-HA-01: True
- harm_primary_screen_used: True
- audit_accepted_QC-PS-05: None
- calibration_DS-PR-13 (not blocking): True

**Overall: pending_audit**

Next step (QC-PS-05): fill audit/pilot_audit.csv, then run `decomp-data score-audit --config ...`.
