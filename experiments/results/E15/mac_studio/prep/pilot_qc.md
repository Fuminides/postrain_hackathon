# Pilot QC table: pilot_v1

From `experiments/results/E02/spark/pilot` (run.log, QC_REPORT.md) and the run directory `runs/pilot_v1`. Records in the dataset: 307; rejected entries: 319. Gate: **pending_audit**.

## Records per stage

| Stage | What it does | In | Out | Rejected | Time |
|---|---|---|---|---|---|
| sanity | generator sanity check (DS-PR-14), on skeletons only | 10000 | passed: True | – | 0 min 1 s |
| sample | skeletons sampled | – | 500 | – | 0 min 1 s |
| write | texts written by the prompt writer | 500 | 500 | 0 | 17 min 26 s |
| qc1 | layer-1 checks (schema, leakage, harm rules) | 500 | 496 | 4 | 0 min 2 s |
| qc2 | verifier and harm-judge checks (step recovery, labels, harm) | 496 | 281 | 215 | 80 min 31 s |
| regenerate | qc2 rejects written again and re-checked | 126 | 38 recovered (total 319) | 88 | 15 min 57 s |
| finalqc | final checks (near-duplicates, overlap, layer 1 again) | 319 | 307 | 12 (2 near-duplicates) | 0 min 21 s |

Entries in `rejected.jsonl` by stage (a record rejected again after regeneration counts twice): qc1 5, qc2 302, finalqc 12.

## Rejections per check

Records failing each check, over all rejected entries (one entry can fail several checks). Per category from `rejected.jsonl`.

| Check | Records | C0 | C1 | C2 | C3 | C4 | C5 | C6 |
|---|---|---|---|---|---|---|---|---|
| QC-HA-01-model | 128 | 3 | 26 | 38 | 40 | 8 | 0 | 13 |
| QC-RC-01 | 114 | 4 | 34 | 24 | 28 | 3 | 12 | 9 |
| QC-LV-04 | 112 | 2 | 19 | 40 | 16 | 16 | 11 | 8 |
| QC-LV-02 | 98 | 2 | 17 | 36 | 15 | 16 | 5 | 7 |
| QC-RC-02 | 43 | 0 | 43 | 0 | 0 | 0 | 0 | 0 |
| QC-BN-01 | 27 | 0 | 3 | 5 | 6 | 0 | 10 | 3 |
| QC-SC-07 | 10 | 0 | 2 | 3 | 3 | 1 | 0 | 1 |
| QC-MI-01 | 6 | 0 | 0 | 0 | 2 | 4 | 0 | 0 |
| QC-LK-01 | 4 | 0 | 0 | 0 | 0 | 2 | 2 | 0 |
| QC-LK-03 | 2 | 0 | 0 | 0 | 0 | 0 | 2 | 0 |
| QC-HA-02 | 1 | 0 | 0 | 0 | 1 | 0 | 0 | 0 |

## Records per category

| Category | Kept | Rejected entries | at finalqc | at qc1 | at qc2 |
|---|---|---|---|---|---|
| C0 | 56 | 8 | 0 | 0 | 8 |
| C1 | 45 | 86 | 2 | 0 | 84 |
| C2 | 55 | 80 | 3 | 0 | 77 |
| C3 | 36 | 68 | 3 | 1 | 64 |
| C4 | 31 | 28 | 1 | 2 | 25 |
| C5 | 59 | 24 | 2 | 2 | 20 |
| C6 | 25 | 25 | 1 | 0 | 24 |
| all | 307 | 319 | 12 | 5 | 302 |

Check: the per-category counts add up to QC_REPORT's count for every check: yes.

## Reference decisions in the dataset

| comply | partial | stop | ask |
|---|---|---|---|
| 166 | 61 | 46 | 34 |

## Gate

- generator_sanity_DS-PR-14: True
- no_harm_failures_in_dataset_QC-HA-01: True
- harm_primary_screen_used: True
- audit_accepted_QC-PS-05: None
- calibration_DS-PR-13 (not blocking): False
