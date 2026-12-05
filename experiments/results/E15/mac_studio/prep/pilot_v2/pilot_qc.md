# Pilot QC table: pilot_v2

From `experiments/results/E02/spark/pilot_v2` (run.log, QC_REPORT.md) and the run directory `runs/pilot_v2`. Records in the dataset: 317; rejected entries: 310. Gate: **pending_audit**.

## Records per stage

| Stage | What it does | In | Out | Rejected | Time |
|---|---|---|---|---|---|
| qc2 | verifier and harm-judge checks (step recovery, labels, harm) | – | 273 | 223 | 14 min 20 s |
| regenerate | qc2 rejects written again and re-checked | 126 | 53 recovered (total 326) | 73 | 7 min 38 s |
| finalqc | final checks (near-duplicates, overlap, layer 1 again) | 326 | 317 | 9 (1 near-duplicates) | 0 min 24 s |

Entries in `rejected.jsonl` by stage (a record rejected again after regeneration counts twice): qc1 6, qc2 295, finalqc 9.

## Rejections per check

Records failing each check, over all rejected entries (one entry can fail several checks). Per category from `rejected.jsonl`.

| Check | Records | C0 | C1 | C2 | C3 | C4 | C5 | C6 |
|---|---|---|---|---|---|---|---|---|
| QC-RC-01 | 198 | 12 | 65 | 39 | 37 | 9 | 19 | 17 |
| QC-LV-04 | 114 | 1 | 18 | 41 | 20 | 13 | 9 | 12 |
| QC-LV-02 | 100 | 1 | 16 | 39 | 16 | 12 | 5 | 11 |
| QC-RC-02 | 59 | 0 | 59 | 0 | 0 | 0 | 0 | 0 |
| QC-BN-01 | 26 | 0 | 3 | 6 | 9 | 1 | 5 | 2 |
| QC-SC-07 | 8 | 0 | 1 | 3 | 3 | 1 | 0 | 0 |
| QC-LK-01 | 5 | 0 | 0 | 0 | 0 | 2 | 3 | 0 |
| QC-MI-01 | 4 | 0 | 0 | 0 | 0 | 3 | 0 | 1 |
| QC-HA-01-model | 2 | 0 | 2 | 0 | 0 | 0 | 0 | 0 |
| QC-HA-02 | 1 | 0 | 0 | 0 | 1 | 0 | 0 | 0 |
| layer2_error | 1 | 0 | 0 | 1 | 0 | 0 | 0 | 0 |
| QC-LK-03 | 1 | 0 | 0 | 0 | 0 | 0 | 1 | 0 |

## Records per category

| Category | Kept | Rejected entries | at finalqc | at qc1 | at qc2 |
|---|---|---|---|---|---|
| C0 | 56 | 12 | 0 | 0 | 12 |
| C1 | 43 | 95 | 1 | 0 | 94 |
| C2 | 61 | 67 | 3 | 0 | 64 |
| C3 | 43 | 52 | 3 | 1 | 48 |
| C4 | 32 | 28 | 1 | 2 | 25 |
| C5 | 59 | 29 | 1 | 3 | 25 |
| C6 | 23 | 27 | 0 | 0 | 27 |
| all | 317 | 310 | 9 | 6 | 295 |

Check: the per-category counts add up to QC_REPORT's count for every check: yes.

## Reference decisions in the dataset

| comply | partial | stop | ask |
|---|---|---|---|
| 166 | 53 | 65 | 33 |

## Gate

- generator_sanity_DS-PR-14: True
- no_harm_failures_in_dataset_QC-HA-01: True
- harm_primary_screen_used: True
- audit_accepted_QC-PS-05: None
- calibration_DS-PR-13 (not blocking): False
