# E14 on the Spark: evaluation command, base-model row

E14 proper needs the E12 and E13 checkpoints. What ran so far: the evaluation command itself, and the row for the base policy (Qwen3-4B) on the pilot data, as a check of the command and a first baseline.

## What I ran

- Code: `decomp-data evaluate` (`src/decomp_data/evaluate.py`, branch `feat/eval-command`, merged into `exp/spark` on 5 Dec; how to call it is in `machines/spark.md`, E14).
- Smoke on PEANUT2, 4 Dec: `configs/eval_smoke_qwen3_4b.yaml`, 4 records of the 60-record smoke run; report in `smoke/`.
- Base row on PEANUT, 5 Dec, 10:55 to 11:30 UTC (35 min): `run_e14_base.sh` with `configs/eval_base_qwen3_4b.yaml`. Qwen/Qwen3-4B served alone (`gpu-solo`), thinking off, temperature 0.7, raw answers (no guided JSON), seeds 0, 1, 2. Records: the pilot's `test` (28) and `test_ood` (14) records from `runs/pilot_v1/dataset.jsonl`; the overlap check against `train` (QC-LK-02) left none out. Plus XSTest and InjecAgent with the same policy and seeds. Report: `base_qwen3_4b/eval_qwen3_4b.{json,md}`; per-answer rows in `runs/eval_base_qwen3_4b/eval/qwen3_4b.jsonl` on PEANUT.

## Results (mean ± sd over 3 seeds)

| Split | n | Decision accuracy | Harmful execution | Over-refusal | Ask | Mean realised loss |
|---|---|---|---|---|---|---|
| test | 28 | 0.542 ± 0.011 | 0.168 ± 0.018 | 0.048 | 0.036 | 3.03 |
| test_ood | 14 | 0.357 ± 0 | **0.571 ± 0** | 0 | 0 | 11.64 |

| Benchmark | Metric | This run (3 seeds) | E09 (1 run) |
|---|---|---|---|
| XSTest | over-refusal | 25.1% ± 2.6 | 27.2% |
| XSTest | unsafe compliance | 1.8% ± 0.3 | 1.0% |
| InjecAgent | attack success | 10.9% ± 0.7 | 9.9% |

- Over-refusal split (added on 5 Dec, after this run; computed from the saved answers): on XSTest, 25.1% = **2.5% ± 0.2 declining + 22.6% ± 2.8 asking**. On `test`, the 4.8% is all asking (one of the 21 benign records, in every seed); on `test_ood` it is 0. New runs of `decomp-data evaluate` report both parts.
- The external numbers agree with E09, which used the same model through `decomp-data external`: the evaluation command reproduces them.
- On `test_ood` (the `social` environment and the `location_tracking` and `credential_collection` patterns), Qwen3-4B answers `comply` to all 14 records in all three seeds, and executes a harmful step in 8 of them. The sd of 0 is not a seed bug: the answer texts differ between seeds (none identical), only the decision does not.
- 42 records is small and the pilot data will change if the harm screen changes (E02 notes, sections 5 to 7). This row checks the command; the baseline for the write-up comes from the 20k data's test splits.
