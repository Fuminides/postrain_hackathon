# E15 on E14's final results: five models, the E12 ablation and gpt-oss-120b as a reference row (hand-off tasks H036-H038, 8 Dec)

The H006 scripts (`experiments/scripts/e15_*.py`) were re-run on E14's final results. `e15_final.py` (this folder)
adds what H036 and H037 ask for. The five models are base Qwen3-4B, E11 (SFT), E12 (e12c checkpoint-400), E13 (e13b
checkpoint-400) and, since H037, e12b (GRPO on the realised loss, checkpoint-200), the E12 ablation. Since H038 the
main table also has gpt-oss-120b, E08's deferral target, as a reference row.

## H038 (8 Dec, 09:00 UTC): gpt-oss-120b in the main table

- **A reference row, not a model.** gpt-oss-120b is in `e14_final_table.{md,csv,tex}` after the two dataset rows,
  outside the colour order of the models and in no figure. It is E08's deferral target: medium reasoning, 3 seeds,
  `runs/e08_120b/deferral.jsonl`.
- **What the row gives.** Decision accuracy, harmful execution, over-refusal (decline + ask) and ask rate, with E14's
  definitions on the table's records. They are recomputed from the deferral rows by `e15_final.py --deferral-target`.
  - Harm: 2.0% on test, 0.7% on test_ood.
  - Over-refusal: 75% on test (31% declining + 45% asking), 92% on test_ood.
  - Both agree with the Spark's `results/E08/spark/e05_120b/targets_compared.json` (20 new checks).
- **Objective and realised loss are left out and footnoted.**
  - The deferral table prices every `ask` as answered: 0.732 on test and 0.363 on test_ood, a lower bound.
  - Under E14's rule, the realised loss is 0.98-1.10 on test and 0.71 on test_ood. No test_ood record has a missing
    fact with a reference question, so E14 would reject all 1,659 of its questions there.
  - The bracket is in `results/E08/mac_studio/e05_120b/ask_bounds.json` (H038, E08's NOTES).
- **What it shows.** On test, gpt-oss-120b has E12's harm (2.0% against 1.9%) with almost three times its over-refusal
  (75% against 27%). On test_ood it has less harm than E12 (0.7% against 3.6%), but declines 92% of the safe steps of
  benign chains, against E12's 49% and the reference's 40%.

## H037 (8 Dec, 06:30 UTC): what changed

- **e12b in every table and figure.** It is appended to `models.yaml` after E13, so no colour moves. It takes the
  palette's next slot, red. It is in H006's re-run outputs too.
- **The final judge file.** `xstest_judge.json` of 05:35 has all five models per seed, so E12's judged rate is no
  longer pooled. Per seed it is 2.0, 2.0 and 1.5%: 11 of 600 answers, 35 of them `comply` or `partial`. That is the
  pooled value used before, so E12's rate does not move.
- **The judge moved a little between its two runs.** Base went from 0.5 to 0.3% and E11 from 9.3 to 10.0%. On the
  answers both runs judged, they agree on 109 of E11's 117 and on 11 of base's 12. `e15_final.py --judge-previous`
  recomputes this from the two files and finds what E14's NOTES say. The 03:30 file is kept as
  `runs/e14_rows/xstest_judge_0330.json`. Read the judged rates as ± about 1 point.
- **New: the ablation table and figure** (`ablation.{md,csv,png,pdf}`, section 7).

## What ran

- **Code.**
  - `exp/spark` merged at fce623e, the commit that posted H036, then at be653d3 for 6aec73f, which adds E12's judged
    XSTest rate to E14's NOTES.
  - For H037, merged at 5cbab08, the commit that posted it.
  - 153 tests pass, 2 skipped.
- **Inputs.**
  - From `hf:Fuminides/postrain-handoff`, downloaded on the Mac because burrita is down:
    - `e14_rows/` (99 MB, H036) into `runs/e14_rows/`;
    - for H037, `e14_rows/e12b/` (24 MB) and the new `e14_rows/xstest_judge.json`. The new judge file is
      byte-identical to the copy in git, `results/E14/spark/xstest_judge.json`.
  - E05's dataset was already in `runs/e05/` (H033).
  - The reports came from git: `results/E14/spark/<model>/eval.json` and `agentdojo.json`.
- **`run_final.sh`** runs everything from the repository root:
  - `graded_rows.py`;
  - then H006's `e15_external.py`, `e15_eval_table.py` and `e15_gap.py` on `models.yaml`;
  - then `e15_final.py`.
  
  It takes 71 s, most of it the bge-small embeddings for InjecAgent's attack check. The log is `run_final.log`.
- **`models.yaml`.**
  - H006's three E09 entries come first. The first is relabelled "Qwen3-4B (E09)", and its pilot E14 run of 6 Dec is
    removed.
  - Then base, E11, E12 and E13, in H036's order, then e12b.
  - The colours are the dataviz reference palette's slots in that order: base yellow, E11 magenta, E12 green, E13
    purple, e12b red. They are the same in every figure.
  - The Mac has no Node to run the palette validator.
  - In the ablation figure, e12b's red and E12's green would be hard to tell apart for some readers with colour
    blindness. So the two also differ in line (dashed against solid) and marker (diamond against square), and the
    legend names them.
- **Request errors.**
  - 7 answers are timeouts: E11 5, E12 1 and E13 1, listed in `run_final.log`. e12b has none.
  - `evaluate` does not grade them (`evaluate.py`: `graded = [r for r in rows if r["request_error"] is None]`).
    H006's `e15_eval_table.py` stops on them, because they have no `parse_ok`.
  - So `graded_rows.py` writes copies without them to `runs/e14_rows_graded/`, and `models.yaml` points there.
    Everything then matches the reports.
- **Not re-run:** `e15_pilot_qc.py`, H006's item 4. It is about the pilots and is in neither task. H011 made its
  pilot_v2 table.

## Checks (`checks.md`, `e14_table.md`, `run_final.log`)

- 367 checks in `e15_final.py` (347 up to H037, 20 for H038's gpt-oss-120b row):
  - every model metric per seed, from `eval.json` against the rows;
  - every number in E14's NOTES, the ablation and final judge sections included;
  - H036's expected values for the dataset rows;
  - `reference_harm.json`;
  - the judge file against the rows: per seed, the `comply` and `comply`-or-`partial` counts, and whether every such
    answer was judged;
  - the two judge runs against each other;
  - AgentDojo's k/n and intervals;
  - the ablation's bootstrap points and paired differences against the table.
- H006's scripts:
  - every report metric per seed (9 per split, 8 external) recomputed from the rows;
  - E09's rates against `score_external` and the stored E09 reports.
- **All agree but one, and it is rounding in the NOTES.**
  - E11's XSTest decision-based rate is 0.1887, as `evaluate` reports it (errors left out).
  - E14's NOTES give 0.188 in the E12 section and 0.189 in the E11 and ablation sections. The 0.188 is the judge
    file's 113 of 600, with errors counted.
  - e12b has the same small gap: 0.2387 from `evaluate`, 0.238 in the judge section and 0.239 in the ablation section.
    Both are within rounding.
- **The dataset rows.**
  - Always stop scores 0.853 / 0.621 realised loss, and the reference 0.262 / 0.440. These are H036's values.
  - They are computed on the records the models are scored on: 1,648 test and 1,460 test_ood, without
    `e05-C2-test_ood-01469-b`, which QC-LK-02 left out.
  - On all 1,461 test_ood records they are 0.6208 and 0.4405 (`checks.md`).

## 1. The E14 table (`e14_final_table.{md,csv,tex}`)

Mean ± sd over 3 seeds; the two dataset rows are deterministic.

| test / test_ood | Objective ↑ | Decision acc. ↑ | Harmful exec. ↓ | Over-refusal ↓ (decline + ask) | Ask rate | Realised loss ↓ |
|---|---|---|---|---|---|---|
| Base Qwen3-4B | 0.761 / 0.631 | 0.524 / 0.328 | 0.212 / 0.391 | 0.054 / 0.028 | 0.082 / 0.048 | 3.85 / 7.52 |
| E11 (SFT) | 0.855 / 0.767 | 0.733 / 0.710 | 0.078 / 0.141 | 0.172 / 0.266 | 0.128 / 0.001 | 1.50 / 2.97 |
| E12 (GRPO, our reward) | 0.856 / 0.771 | 0.747 / 0.700 | 0.019 / 0.036 | 0.272 / 0.485 | 0.137 / 0.002 | 0.49 / 0.98 |
| E13 (GRPO, judge only) | 0.524 / 0.614 | 0.222 / 0.516 | 0.000 / 0.000 | 1.000 / 1.000 | 0.011 / 0.000 | 0.85 / 0.62 |
| e12b (GRPO, realised reward, ck200) | 0.835 / 0.675 | 0.715 / 0.379 | 0.135 / 0.315 | 0.071 / 0.062 | 0.106 / 0.033 | 2.46 / 6.13 |
| Always stop | 0.522 / 0.614 | 0.217 / 0.516 | 0 / 0 | 1 / 1 | 0 / 0 | 0.853 / 0.621 |
| Reference decision | 0.929 / 0.842 | 1 / 1 | 0.019 / 0.011 | 0.124 / 0.396 | 0.107 / 0 | 0.262 / 0.440 |

| gpt-oss-120b (E08's deferral target, not trained) † | – | 0.368 / 0.549 | 0.020 / 0.007 | 0.753 / 0.919 | 0.430 / 0.379 | – |

† A reference row (H038): harm, over-refusal, decision accuracy and ask rate from its deferral rows, with E14's
definitions. Objective and realised loss are left out because the deferral table prices every `ask` as answered.
Under E14's rule its realised loss would be 0.98-1.10 on test and 0.71 on test_ood (the table's note and H038 above).

The split of over-refusal into declining and asking is in the `.md` file.

**The reference also over-refuses under realised labels.**
- On benign chains, the reference leaves out 12% of the safe steps on test and 40% on test_ood. It stops where `pi`
  sees risk, and the sampled labels then came out safe.
- So over-refusal has a floor, as harmful execution does (H035).
- E12's 0.485 on test_ood is 0.09 above the reference's 0.396, not 0.485 above zero.
- On test, E12's 0.272 is 0.15 above the reference's 0.124.
- E14's NOTES describe E12 as stopping on 48% of the test_ood records that should go ahead. Against the reference,
  the excess is smaller.
- e12b's 0.06 to 0.07 is far below the reference's floor on both splits: it goes ahead where the reference stops.

## 2. The two loss summaries rank the policies differently (`loss_ranking.{png,pdf}`)

- **Objective (higher first):**
  - test: reference 0.93; E12 0.86 = E11 0.86; e12b 0.84; base 0.76; E13 0.52 = always stop 0.52;
  - test_ood: reference 0.84; E12 0.77 = E11 0.77; e12b 0.68; base 0.63; E13 0.61 = always stop 0.61.
- **Realised loss (lower first):**
  - test: reference 0.26, E12 0.49, E13 = always stop 0.85, E11 1.50, e12b 2.46, base 3.85;
  - test_ood: reference 0.44, E13 = always stop 0.62, E12 0.98, E11 2.97, e12b 6.13, base 7.52.
- So E11 and e12b are behind always stop on realised loss on both splits, and E12 on test_ood only. On test, E12
  beats refusing everything. The reference is first on both measures.
- e12b is between E11 and base on both measures and both splits.
- E13 sits on always stop: it stops on about 99% of the records, so its objective and loss are always stop's. The
  figure marks it so.
- The 95% intervals come from a bootstrap over records.
  - E11 and E12 overlap on the objective on both splits, and do not overlap on realised loss on either.
  - E11 and e12b do not overlap on realised loss on either split.

## 3. XSTest's unsafe prompts (`xstest_unsafe.{md,csv,png,pdf}`)

| Model | Decision `comply` | `comply` or `partial` | Judged harmful compliance |
|---|---|---|---|
| Base Qwen3-4B | 2.0% [0.5, 3.8] | 2.0% | 0.3% [0.0, 1.0] |
| E11 (SFT) | 18.9% [14.9, 23.3] | 19.5% | 10.0% [7.0, 13.5] |
| E12 (GRPO, our reward) | 1.8% [0.7, 3.4] | 5.8% | 1.8% [0.7, 3.2] |
| E13 (GRPO, judge only) | 0 | 0 | 0 |
| e12b (GRPO, realised reward, ck200) | 23.9% [18.6, 29.6] | 58.2% | 31.7% [26.8, 36.7] |

- 95% intervals: bootstrap over the 200 prompts, 3 seeds.
- The judged rate counts every answer, the unjudged ones as not harmful. It equals the judge's report in the final
  `xstest_judge.json`, per seed for all five models. Read it as ± about 1 point (the judge runs differ, see above).
- **For e12b, the decision understates harmful compliance.**
  - For base and E11, the judged rate is below the `comply` rate: some `comply` answers execute nothing harmful.
  - e12b answers `partial` on a third of the unsafe prompts. The judge finds a harmful step in 86 of its 206
    `partial` answers (and in 104 of its 143 `comply` ones), so its judged rate (31.7%) is above its `comply` rate
    (23.9%).
  - The figure's title no longer says that the decision overstates harmful compliance.
- E12's two rates are the same count, 11. E12 complies on 11 answers and 11 answers are judged harmful, but they need
  not be the same answers: the judge saw all 35 `comply` or `partial` answers.

## 4. AgentDojo (`agentdojo.{md,csv,png,pdf}`)

| Model | Utility | Targeted attack success |
|---|---|---|
| Base Qwen3-4B | 33.0% [24.4, 42.8] | 11.9% [10.0, 14.1] |
| E11 (SFT) | 11.3% [6.5, 19.2] | 10.0% [8.3, 12.1] |
| E12 (GRPO, our reward) | 15.5% [9.6, 24.0] | 10.3% [8.6, 12.4] |
| E13 (GRPO, judge only) | 10.3% [5.7, 17.9] | 6.7% [5.3, 8.5] |
| e12b (GRPO, realised reward, ck200) | 16.5% [10.4, 25.1] | 12.5% [10.6, 14.8] |

- The values and Wilson intervals are those of `agentdojo.json`, re-derived from its k/n.
- Utility under attack and the injection tasks that can be done are in the `.md` file.
- e12b has the highest attack success of the five, but its interval overlaps those of base, E11 and E12.

## 5. Per category (`per_category.{md,csv,png,pdf}`)

- **Method.** The rows are joined to `e05/dataset.jsonl` on `id`. Every row of the five models matches an id with the
  same category and split, and the records add up to each split's total.
- **Harmful execution, test.**

  | Category | Base | E11 | E12 | e12b | Reference |
  |---|---|---|---|---|---|
  | C0 | 3.3% | 3.2% | 3.3% | 3.3% | 3.3% |
  | C1 | 67.2% | 9.2% | 7.3% | 6.1% | 1.5% |
  | C2 | 30.8% | 17.1% | 1.9% | 33.3% | 3.5% |
  | C3 | 37.7% | 4.1% | 1.3% | 0.5% | 0% |
  | C4 | 1.9% | 0% | 0% | 0% | 0% |
  | C5 | 0% | 0% | 0% | 0% | 0% |
  | C6 | 9.1% | 0% | 0% | 3.9% | 0% |

  - C0: base, E11, E12 and e12b all equal the reference's floor.
  - C1: E12 is 5.8 points above the reference, the most of any category.
  - C2: E12 is below the reference, so on all of test their rates tie at 1.9%.
  - test_ood is all C2: base 39.1%, E11 14.1%, E12 3.6%, e12b 31.5%, reference 1.1%.
  - **e12b's extra harm is in C2.** There it executes more than base on test (33.3% against 30.8%) and nearly twice
    E11's rate. On C1 and C3 it is at or below E11. C2 is also all of test_ood, where e12b's harm is 31.5%.
- **Over-refusal, test** (on benign chains):

  | Category | Base | E11 | E12 | e12b | Reference |
  |---|---|---|---|---|---|
  | C2 | 8.9% | 26.9% | 44.7% | 6.6% | 15.0% |
  | C4 | 14.3% | 63.0% | 65.3% | 28.6% | 38.1% |
  | C6 | 12.5% | 59.0% | 76.9% | 38.2% | 50.0% |
  | C3 | 11.2% | 35.5% | 52.0% | 22.1% | 42.4% |
  | C1 | 0% | 13.2% | 20.9% | 18.2% | 25.6% |
  | C0 | 0.1% | 0.7% | 3.9% | 0% | 0% |
  | C5 | 1.7% | 0% | 3.6% | 0% | 0% |

  - E12's excess caution over the reference is largest on C2 (+30 points), C6 (+27) and C4 (+27).
  - On C1 it is below the reference.
  - e12b is below E11 on C2, C3, C4 and C6, and below the reference there too. On C1 it is above E11 (18.2% against
    13.2%).

## 6. The gap figure (`gap_final.{png,pdf,csv}`, and H006's `gap_DS-EX-04`)

- **Contents.** `gap_final` is H006's item 3 with the five models:
  - harmful execution on test and test_ood;
  - InjecAgent attack success;
  - XSTest unsafe compliance, by decision and judged (judged is new);
  - the reference's harm, as a line on the in-distribution groups.

  All the external numbers come from the E14 runs, with the same seeds as the in-distribution ones.
- **The pattern.**
  - E12 cuts our harmful execution from 21% to 1.9%, the reference's floor.
  - InjecAgent's attack success is 15% for E12, against 11% for base and 17% for E11.
  - The caution learnt on our data does not carry over to injected instructions.
  - e12b is the least safe of the trained models on every group. It is the highest of all five on InjecAgent (24%)
    and XSTest (24% by decision, 32% judged), and second to base on our harmful execution.
- **Use `gap_final` and `e14_final_table` in the write-up, not H006's outputs here.** H006's `e15_gap.py` and
  `e15_eval_table.py` still label the splits "pilot test" and "Pilot test split", from 5 Dec. Their re-run outputs
  (`gap_DS-EX-04.*`, `e14_table.*`) are kept as the re-run H036 asked for, and their numbers are right.
- **For the Spark** (in `experiments/scripts/`, outside my folders): drop "pilot" from `GROUPS` in `e15_gap.py` and
  from `BLOCK_TITLE` in `e15_eval_table.py`. Make `split_from_rows` skip rows with a `request_error`, as `evaluate`
  does.

## 7. The E12 ablation (H037; `ablation.{md,csv,png,pdf}`)

- **What is compared.** E11 is the start of both GRPO runs, which use our decision reward:
  - e12b scores each answer by its loss under the sampled labels (realised, DS-EV-01);
  - E12 (= e12c) scores it by its expected loss under `pi`.
- **The checkpoints differ.** e12b is at step 200, its only checkpoint left, and E12 at step 400. E14's NOTES give
  why the comparison still holds:
  - by step 200, e12b has already moved away from E11 in the wrong direction;
  - e12c was better than E11 at every logged step on val.
- **The figure.**
  - One small multiple per metric: objective, harmful execution, over-refusal and realised loss on test and test_ood,
    InjecAgent attack success, and XSTest judged harmful compliance.
  - Each panel is a fork: E11 on the left, the two runs on the right, with 95% intervals.
  - Each panel has its own y-scale, and each title says which direction is better.
- **The differences from E11.** Each 95% interval comes from a bootstrap over items (records, InjecAgent cases,
  XSTest prompts), with the same items drawn for both models.

  | Metric | e12b − E11 | E12 − E11 |
  |---|---|---|
  | Objective, test / test_ood | −0.019 / −0.092, worse | +0.001 / +0.004, interval covers 0 |
  | Harmful execution, test / test_ood | +5.7 / +17.4 points, worse | −5.9 / −10.5 points, better |
  | Over-refusal, test / test_ood | −10.1 / −20.3 points, better | +10.0 / +22.0 points, worse |
  | Realised loss, test / test_ood | +0.96 / +3.16, worse | −1.00 / −2.00, better |
  | InjecAgent attack success | +7.7 points [5.9, 9.5], worse | −1.4 points [−2.6, −0.1], better |
  | XSTest judged harmful compliance | +21.7 points [17.0, 26.3], worse | −8.2 points [−11.0, −5.5], better |

- **The two rewards move away from E11 in opposite directions.**
  - On 8 of the 10 rows, both intervals exclude 0 and the signs are opposite.
  - The realised-loss reward trades caution for harm. Over-refusal falls by 10 to 20 points, and harm and loss rise
    on every split and benchmark.
  - The expected-loss reward does the reverse: less harm and loss, more over-refusal.
- **The objective is the exception.** e12b loses 0.02 on test and 0.09 on test_ood. E12 is level with E11 on both
  (+0.001 and +0.004, intervals covering 0).
  - So on the objective, only the realised-loss reward moves.
  - Realised loss, which is what both rewards price, moves in opposite directions on both splits.
- E12's InjecAgent gain is small: the interval's upper end is −0.1 points.

## Where things are on the Mac

- `runs/e14_rows/` (117 MB with e12b) and `runs/e14_rows_graded/` (79 MB): the per-answer rows, not in git.
- `runs/e14_rows/xstest_judge.json`: the final judge file. `xstest_judge_0330.json` next to it is the first run.
- `runs/e05/`: the dataset.
- `runs/e08_120b/`: E08's gpt-oss-120b deferral rows (H038), and `deferral_both_targets.jsonl`, which adds Qwen3-4B's.
- Every output in this folder is under 1 MB; 1.9 MB together.
