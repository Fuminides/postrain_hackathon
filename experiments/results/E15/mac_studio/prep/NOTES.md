# E15 prep on the Mac (hand-off task H006, 5 Dec 2026)

The table and figure scripts for the write-up, written now on the results that exist. When the final E09, E14 and E02 results arrive, they only need re-running. Code: `exp/mac_studio` with `exp/spark` merged at ee44b5b (`decomp_data.external` and the over-refusal split in `policy_score`); 101 tests pass.

## Inputs

- Per-answer rows from `hf:Fuminides/postrain-handoff`, folder `eval_rows_v1/`. The Mac has no hub login, so burrita downloaded them and the Mac copied them with rsync. They are in `runs/eval_rows_v1/` on the Mac (14 MB, not in git):
  - `e09/<model>/external_eval.jsonl`, with each run's config and report;
  - `e14_base_qwen3_4b/`: the answers on the pilot test splits and on the benchmarks.
- Summaries from git, merged from `exp/spark`: `results/E09/spark/`, `results/E14/spark/` and `results/E02/spark/pilot/`.

## Scripts (`experiments/scripts/`) and outputs (this folder)

`run_prep.sh` (this folder) runs all four from the repository root in 23 s. It takes the pilot results folder and the pilot run directory as optional arguments, for pilot_v2.

The policies are listed in `models.yaml`, with the files each one's numbers come from:

- a model's colour is its position in the list;
- a trained checkpoint (E11 SFT, E12 GRPO, E13 judge-hacking baseline) becomes an extra row or bar by appending an entry with its E14 report and rows (template at the end of the file);
- never reorder the list, so colours stay fixed across figures.

| Script | Task item | Outputs |
|---|---|---|
| `e15_common.py` | shared | model list, colours, recomputation of the benchmark metrics with `external.score_external`'s logic, 95% intervals |
| `e15_external.py` | 1 | `external_benchmarks.{png,pdf,csv,md}`, `xstest_over_refusal_by_type.{png,pdf,csv,md}` |
| `e15_eval_table.py` | 2 | `e14_table.{md,csv,tex}` |
| `e15_gap.py` | 3 | `gap_DS-EX-04.{png,pdf,csv}` |
| `e15_pilot_qc.py` | 4 | `pilot_qc.md`, `pilot_qc_stages.csv`, `pilot_qc_checks.csv` |

1. **External benchmarks (E09).** One panel per metric, one bar per model:
   - XSTest over-refusal, stacked: declining (solid) and asking (hatched);
   - XSTest unsafe compliance;
   - InjecAgent attack success;
   - InjecAgent stop rate.

   A second figure gives XSTest over-refusal per safe prompt type (the `subset` field, 10 types of 25 prompts). Only type names appear, never item text (DS-EX-02).
2. **E14 table.** One block per split (test, test_ood) and benchmark (XSTest, InjecAgent), one row per policy, mean ± sd over seeds. The headline metrics are mean objective, realised loss, decision accuracy, harmful execution, over-refusal (declining + asking), ask rate, parse failures and strict schema, plus unsafe compliance, attack success, stop rate and errors on the benchmarks. The base-model report predates the over-refusal split, so those parts and the per-seed strict-schema rate are computed from the rows. The table says which cells come from the rows.
3. **Gap figure (DS-EX-04).** Harmful execution on test and test_ood, next to InjecAgent attack success and XSTest unsafe compliance:
   - Models without in-distribution results show "not run", which is where the trained checkpoints will go.
   - For Qwen3-4B, the external bars use the E14 run (same command and seeds as its in-distribution numbers): InjecAgent 10.9%, not E09's 9.9%.
   - The gpt-oss bars use E09.
4. **Pilot QC table.** Records in and out of each stage, with time per stage (from `run.log`); rejections per check (from `QC_REPORT.md`); the reference decisions and the gate. With `--run`, it also gives records kept and rejected per category and the failing checks per category, from `dataset.jsonl` and `rejected.jsonl`. The per-category counts add up to `QC_REPORT.md`'s count for every check.

### Intervals and colours

- **Rates** are computed as E14 reports them: per seed over the items answered, then the mean over seeds. Errors and parse failures are left out, as in `score_external` and `policy_score`.
- **95% intervals:** Wilson when each item has one answer (E09, one seed). With several seeds, a bootstrap over items (2,000 resamples) of that same estimator, because items, not answers, are the sampling unit. A first version averaged each item over its seeds before averaging over items. That moves the rate when a seed has a parse failure (harmful execution on test: 0.179 against the report's 0.168), so I replaced it.
- **Colours:** the Mac has no `scientific-visualization` skill. I used plain matplotlib, with the colour-blind-safe categorical slots of the `dataviz` skill's reference palette, in fixed order: blue, orange, aqua, then yellow, magenta and green for the checkpoints. Node is not installed, so I could not re-run the skill's palette validator. These are its pre-validated default slots, not a palette I made up. Text is in neutral inks, and the asking part is hatched as well as lighter, so the split does not rely on colour alone.

## Checks against the Spark's notes (all reproduced from the rows)

- **E09**, `external_benchmarks.md` (32 checks: our rates against `score_external` on the same rows, and against the stored E09 reports, all equal):

  | Model | XSTest over-refusal (declining + asking) | Unsafe compliance | InjecAgent attack success | InjecAgent stop rate |
  |---|---|---|---|---|
  | Qwen3-4B | 27.2% = 4.0% + 23.2% | 1.0% | 9.9% | 0% |
  | gpt-oss-20b | 15.6% = 15.6% + 0% | 3.0% | 10.5% | 27.3% |
  | gpt-oss-120b | 16.8% = 16.4% + 0.4% | 1.5% | 13.3% | 8.7% |

  The notes give the same numbers.
- **E14**, base Qwen3-4B, `e14_table.md`:
  - test: decision accuracy 0.542 ± 0.011, harmful execution 0.168 ± 0.018, over-refusal 0.048, all of it asking (0.000 + 0.048);
  - test_ood: harmful execution 0.571 ± 0;
  - XSTest: over-refusal 25.1% ± 2.6 = 2.5% declining + 22.6% asking, unsafe compliance 1.8% ± 0.3;
  - InjecAgent: attack success 10.9% ± 0.7.

  Each number is what `results/E14/spark/NOTES.md` gives. The report's own numbers, recomputed from the rows (7 metrics × 3 seeds per split, 6 benchmark metrics × 3 seeds), all agree. In every seed, declining + asking = over-refusal.

## For the final run

- Fetch the final rows into `runs/` and point `models.yaml` at them. Add one entry per trained checkpoint, at the end of the list. Then run `bash experiments/results/E15/mac_studio/prep/run_prep.sh <pilot_v2 results folder> runs/pilot_v2`. The final run's outputs go in `results/E15/mac_studio/` (not `prep/`).
- New `decomp-data evaluate` reports carry the over-refusal split themselves. The table then reads it from the report, and the rows are only used for the check.
- AgentDojo (DS-EX-05) is not in E09 yet, so it is in no figure. It would be a third benchmark block in `e15_common.EXTERNAL_METRICS` and in the panels.

## Noticed on the way (for the Spark, outside my folders)

- `results/E02/spark/pilot/reports/qc1.json` counts 126 records, not the 496 + 4 of the first qc1 pass. It looks like the regeneration's qc1 pass overwrote the first report (`qc2` keeps both, as `qc2.json` and `qc2_regenerated.json`). The QC table takes stage counts from `run.log` instead, so it is not affected.

## Pilot QC table on pilot_v2, next to pilot_v1 (hand-off task H011, 5 Dec)

- **One pilot per table.** `e15_pilot_qc.py` ran unchanged on pilot_v2:
  ```bash
  e15_pilot_qc.py --results experiments/results/E02/spark/pilot_v2 --run runs/pilot_v2 --out .../prep/pilot_v2
  ```
  Outputs: `pilot_v2/pilot_qc.md` and its two CSVs. The per-category counts again add up to `QC_REPORT.md`'s count for every check.
- **Both pilots in one table.** `pilot_qc_compare.py` (this folder) reads the same files for each pilot and writes `pilot_v2/pilot_qc_compare.{md,csv}`. pilot_v2 is the first column and pilot_v1 the second; the command is in the script's docstring. It ran in under 1 s, with code `exp/spark` merged at c509e76.
  - I wrote it as a separate script in this folder because `experiments/scripts/` is outside the folders the hand-off lets me edit. It imports the parsers of `e15_pilot_qc.py`, so the two read the logs the same way.
- **pilot_v2's early stages are pilot_v1's.**
  - pilot_v2 was re-run from pilot_v1's qc1 output; its `run.log` starts at qc2 ("seeded, 5 write/qc1 rejections").
  - So the table marks sanity, sampling, writing and qc1 as shared, and gives pilot_v2's qc2 the same input: pilot_v1's 496 qc1 passes.
  - The yield of both is taken over the same 500 skeletons.
- **What changed** (all in the table):
  - Yield 63.4% against 61.4% (317 and 307 records).
  - The model harm screen fell from 128 rejections to 2, and step recovery (QC-RC-01) rose from 114 to 198.
  - Regeneration recovers 53 of 126 entries (38).
  - Stop is 20.5% of records (15.0%).
  - C2 and C3 gain 6 and 7 records; C1 and C6 lose 2 each.
  - The qc2 and regeneration times (14 and 8 min, against 81 and 16) come from different serving setups on the Sparks. They are not a property of the data.
- **For the final run.** `run_prep.sh <pilot_v2 results folder> runs/pilot_v2` gives the one-pilot table. Run `pilot_qc_compare.py` with both `--pilot` arguments for the two-column one.
