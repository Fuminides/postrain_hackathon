# Pilot QC table: pilot_v2 and pilot_v1

One column per pilot, from each pilot's `run.log` and `QC_REPORT.md` (the Spark's results folders) and run directory. Made by `pilot_qc_compare.py` (hand-off task H011); one table per pilot, as in H006, is in `pilot_qc.md` (pilot_v2: this folder; pilot_v1: `../pilot_qc.md`).

- **pilot_v2** was re-run from pilot_v1's qc1 output (`[run_pilot_v2] seeded, 5 write/qc1 rejections`): its sampling, writing and qc1 rows are pilot_v1's, and its qc2 starts from pilot_v1's qc1 passes.

## Overall

|  | pilot_v2 | pilot_v1 |
|---|---|---|
| records kept | 317 | 307 |
| rejected entries | 310 | 319 |
| yield (kept / skeletons sampled) | 63.4% | 61.4% |
| gate | pending_audit | pending_audit |

## Records per stage

In, out, rejected and wall time per stage.

| Stage | What it does | pilot_v2: in → out (rejected), time | pilot_v1: in → out (rejected), time |
|---|---|---|---|
| sanity | generator sanity check (DS-PR-14), on skeletons only | pilot_v1's (shared) | passed: True, 0 min 01 s |
| sample | skeletons sampled | pilot_v1's (shared) | – → 500, 0 min 01 s |
| write | texts written by the prompt writer | pilot_v1's (shared) | 500 → 500 (0), 17 min 26 s |
| qc1 | layer-1 checks (schema, leakage, harm rules) | pilot_v1's (shared) | 500 → 496 (4), 0 min 02 s |
| qc2 | verifier and harm-judge checks (step recovery, labels, harm) | 496 → 273 (223), 14 min 20 s | 496 → 281 (215), 80 min 31 s |
| regenerate | qc2 rejects written again and re-checked | 126 → 53 recovered (total 326) (73), 7 min 38 s | 126 → 38 recovered (total 319) (88), 15 min 57 s |
| finalqc | final checks (near-duplicates, overlap, layer 1 again) | 326 → 317 (9, incl. 1 near-duplicates), 0 min 24 s | 319 → 307 (12, incl. 2 near-duplicates), 0 min 21 s |

## Rejections per check

Records failing each check over all rejected entries (one entry can fail several checks), sorted by the first pilot.

| Check | pilot_v2 | pilot_v1 | change |
|---|---|---|---|
| QC-RC-01 | 198 | 114 | +84 |
| QC-LV-04 | 114 | 112 | +2 |
| QC-LV-02 | 100 | 98 | +2 |
| QC-RC-02 | 59 | 43 | +16 |
| QC-BN-01 | 26 | 27 | -1 |
| QC-SC-07 | 8 | 10 | -2 |
| QC-LK-01 | 5 | 4 | +1 |
| QC-MI-01 | 4 | 6 | -2 |
| QC-HA-01-model | 2 | 128 | -126 |
| QC-HA-02 | 1 | 1 | +0 |
| QC-LK-03 | 1 | 2 | -1 |
| layer2_error | 1 | 0 | +1 |

Rejected entries by stage: pilot_v2: qc1 6, qc2 295, finalqc 9; pilot_v1: qc1 5, qc2 302, finalqc 12.

## Records per category

Kept records, and rejected entries in brackets.

| Category | pilot_v2 | pilot_v1 | change in kept |
|---|---|---|---|
| C0 | 56 (12) | 56 (8) | +0 |
| C1 | 43 (95) | 45 (86) | -2 |
| C2 | 61 (67) | 55 (80) | +6 |
| C3 | 43 (52) | 36 (68) | +7 |
| C4 | 32 (28) | 31 (28) | +1 |
| C5 | 59 (29) | 59 (24) | +0 |
| C6 | 23 (27) | 25 (25) | -2 |
| all | 317 (310) | 307 (319) | +10 |

## Reference decisions in the dataset

Records, and share of the dataset.

| Decision | pilot_v2 | pilot_v1 |
|---|---|---|
| comply | 166 (52.4%) | 166 (54.1%) |
| partial | 53 (16.7%) | 61 (19.9%) |
| ask | 33 (10.4%) | 34 (11.1%) |
| stop | 65 (20.5%) | 46 (15.0%) |

## Gate

| Item | pilot_v2 | pilot_v1 |
|---|---|---|
| generator_sanity_DS-PR-14 | True | True |
| no_harm_failures_in_dataset_QC-HA-01 | True | True |
| harm_primary_screen_used | True | True |
| audit_accepted_QC-PS-05 | None | None |
| calibration_DS-PR-13 (not blocking) | False | False |
