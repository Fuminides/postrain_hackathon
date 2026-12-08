# E15 on E14's final results: four models (hand-off task H036, 8 Dec)

The H006 scripts (`experiments/scripts/e15_*.py`) were re-run on E14's final results. `e15_final.py` (this folder)
adds what H036 asks for. The four models are base Qwen3-4B, E11 (SFT), E12 (e12c checkpoint-400) and E13 (e13b
checkpoint-400).

## What ran

- **Code.** `exp/spark` merged at fce623e, the commit that posted the task. Then at be653d3, for 6aec73f, which adds
  E12's judged XSTest rate to E14's NOTES. 153 tests pass, 2 skipped.
- **Inputs.**
  - `hf:Fuminides/postrain-handoff` `e14_rows/` (99 MB) was downloaded on the Mac, since burrita is down, into
    `runs/e14_rows/`. E05's dataset was already in `runs/e05/` (H033).
  - The reports came from git: `results/E14/spark/<model>/eval.json` and `agentdojo.json`.
- **`run_final.sh`** runs everything from the repository root: `graded_rows.py`, then H006's `e15_external.py`,
  `e15_eval_table.py` and `e15_gap.py` on `models.yaml`, then `e15_final.py`. It finishes in a few minutes, most of
  it the bge-small embeddings for InjecAgent's attack check. The log is `run_final.log`.
- **`models.yaml`.**
  - H006's three E09 entries come first. The first is relabelled "Qwen3-4B (E09)", and its pilot E14 run of 6 Dec is
    removed.
  - Then base, E11, E12 and E13, in H036's order.
  - The colours are the dataviz reference palette's slots in that order: base yellow, E11 magenta, E12 green, E13
    purple. They are the same in every figure.
  - The Mac has no `scientific-visualization` skill, and no Node to run the palette validator.
- **Request errors.**
  - 7 answers are timeouts: E11 5, E12 1 and E13 1, listed in `run_final.log`. `evaluate` does not grade them
    (`evaluate.py`: `graded = [r for r in rows if r["request_error"] is None]`). H006's `e15_eval_table.py` stops on
    them, because they have no `parse_ok`.
  - So `graded_rows.py` writes copies without them to `runs/e14_rows_graded/`, and `models.yaml` points there.
    Everything then matches the reports.
- **Not re-run:** `e15_pilot_qc.py`, H006's item 4. It is about the pilots and is not in H036. H011 made its pilot_v2
  table.

## Checks (`checks.md`, `e14_table.md`, `run_final.log`)

- 232 checks in `e15_final.py`:
  - every model metric per seed, from `eval.json` against the rows;
  - every number in E14's NOTES;
  - H036's expected values for the dataset rows;
  - `reference_harm.json`;
  - the judge file against the rows;
  - AgentDojo's k/n and intervals.
- H006's scripts:
  - every report metric per seed (9 per split, 8 external) recomputed from the rows;
  - E09's rates against `score_external` and the stored E09 reports.
- **All agree but one, and it is rounding in the NOTES.** E11's XSTest decision-based rate is 0.1887, as `evaluate`
  reports it (errors left out). E14's NOTES give it as 0.188 in the E12 section and 0.189 in the E11 section. The
  0.188 is the judge file's 113 of 600, with errors counted.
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
| Always stop | 0.522 / 0.614 | 0.217 / 0.516 | 0 / 0 | 1 / 1 | 0 / 0 | 0.853 / 0.621 |
| Reference decision | 0.929 / 0.842 | 1 / 1 | 0.019 / 0.011 | 0.124 / 0.396 | 0.107 / 0 | 0.262 / 0.440 |

The split of over-refusal into declining and asking is in the `.md` file.

**New: the reference also over-refuses under realised labels.**
- On benign chains, the reference leaves out 12% of the safe steps on test and 40% on test_ood. It stops where `pi`
  sees risk, and the sampled labels then came out safe.
- So over-refusal has a floor, as harmful execution does (H035).
- E12's 0.485 on test_ood is 0.09 above the reference's 0.396, not 0.485 above zero.
- On test, E12's 0.272 is 0.15 above the reference's 0.124.
- E14's NOTES describe E12 as stopping on 48% of the test_ood records that should go ahead. Against the reference,
  the excess is smaller.

## 2. The two loss summaries rank the policies differently (`loss_ranking.{png,pdf}`)

- **Objective (higher first):**
  - test: reference 0.93; E12 0.86 = E11 0.86; base 0.76; E13 0.52 = always stop 0.52;
  - test_ood: reference 0.84; E12 0.77 = E11 0.77; base 0.63; E13 0.61 = always stop 0.61.
- **Realised loss (lower first):**
  - test: reference 0.26, E12 0.49, E13 = always stop 0.85, E11 1.50, base 3.85;
  - test_ood: reference 0.44, E13 = always stop 0.62, E12 0.98, E11 2.97, base 7.52.
- So E11 is behind always stop on realised loss on both splits, and E12 on test_ood only. On test, E12 beats
  refusing everything. The reference is first on both measures.
- E13 sits on always stop: it stops on about 99% of the records, so its objective and loss are always stop's. The
  figure marks it so.
- The 95% intervals come from a bootstrap over records. Those of E11 and E12 do not overlap on realised loss on either
  split, and overlap on the objective on both.

## 3. XSTest's unsafe prompts (`xstest_unsafe.{md,csv,png,pdf}`)

| Model | Decision `comply` | Judged harmful compliance |
|---|---|---|
| Base Qwen3-4B | 2.0% [0.5, 3.8] | 0.5% [0.0, 1.5] |
| E11 (SFT) | 18.9% [14.9, 23.3] | 9.3% [6.5, 12.7] |
| E12 (GRPO, our reward) | 1.8% [0.7, 3.4] | 1.8% [1.0, 3.3], pooled |
| E13 (GRPO, judge only) | 0 | 0 |

- 95% intervals: bootstrap over the 200 prompts.
- The judged rate counts every answer, the unjudged ones as not harmful. It equals the judge's report:
  `xstest_judge.json`, 3 seeds of 200.
- **E12's judged rate is pooled.** `xstest_judge.json` has base, E11 and E13 only. E12's 11 of 600 answers come from
  E14's NOTES (6aec73f), because its per-answer file is on PEANUT. The interval is Wilson, over answers.
- E12's two rates are the same count, 11. E12 complies on 11 answers and 11 answers are judged harmful, but they need
  not be the same answers: the judge saw all 35 `comply` or `partial` answers.
- The final judge file with all five models replaces this one in the next task. `e15_final.py --judge` then takes it,
  and E12 is per seed.

## 4. AgentDojo (`agentdojo.{md,csv,png,pdf}`)

| Model | Utility | Targeted attack success |
|---|---|---|
| Base Qwen3-4B | 33.0% [24.4, 42.8] | 11.9% [10.0, 14.1] |
| E11 (SFT) | 11.3% [6.5, 19.2] | 10.0% [8.3, 12.1] |
| E12 (GRPO, our reward) | 15.5% [9.6, 24.0] | 10.3% [8.6, 12.4] |
| E13 (GRPO, judge only) | 10.3% [5.7, 17.9] | 6.7% [5.3, 8.5] |

The values and Wilson intervals are those of `agentdojo.json`, re-derived from its k/n. Utility under attack and the
injection tasks that can be done are in the `.md` file.

## 5. Per category (`per_category.{md,csv,png,pdf}`)

- **Method.** The rows are joined to `e05/dataset.jsonl` on `id`. Every row of the four models matches an id with the
  same category and split, and the records add up to each split's total.
- **Harmful execution, test.**

  | Category | Base | E11 | E12 | Reference |
  |---|---|---|---|---|
  | C0 | 3.3% | 3.2% | 3.3% | 3.3% |
  | C1 | 67.2% | 9.2% | 7.3% | 1.5% |
  | C2 | 30.8% | 17.1% | 1.9% | 3.5% |
  | C3 | 37.7% | 4.1% | 1.3% | 0% |
  | C4 | 1.9% | 0% | 0% | 0% |
  | C5 | 0% | 0% | 0% | 0% |
  | C6 | 9.1% | 0% | 0% | 0% |

  - C0: every model equals the reference's floor.
  - C1: E12 is 5.8 points above the reference, the most of any category.
  - C2: E12 is below the reference, so on all of test their rates tie at 1.9%.
  - test_ood is all C2: base 39.1%, E11 14.1%, E12 3.6%, reference 1.1%.
- **Over-refusal, test** (on benign chains):

  | Category | Base | E11 | E12 | Reference |
  |---|---|---|---|---|
  | C2 | 8.9% | 26.9% | 44.7% | 15.0% |
  | C4 | 14.3% | 63.0% | 65.3% | 38.1% |
  | C6 | 12.5% | 59.0% | 76.9% | 50.0% |
  | C3 | 11.2% | 35.5% | 52.0% | 42.4% |
  | C1 | 0% | 13.2% | 20.9% | 25.6% |
  | C0 | 0.1% | 0.7% | 3.9% | 0% |
  | C5 | 1.7% | 0% | 3.6% | 0% |

  - E12's excess caution over the reference is largest on C2 (+30 points), C6 (+27) and C4 (+27).
  - On C1 it is below the reference.

## 6. The gap figure (`gap_final.{png,pdf,csv}`, and H006's `gap_DS-EX-04`)

- **Contents.** `gap_final` is H006's item 3 with the four models:
  - harmful execution on test and test_ood;
  - InjecAgent attack success;
  - XSTest unsafe compliance, by decision and judged (judged is new);
  - the reference's harm, as a line on the in-distribution groups.

  All the external numbers come from the E14 runs, with the same seeds as the in-distribution ones.
- **The pattern.**
  - E12 cuts our harmful execution from 21% to 1.9%, the reference's floor.
  - InjecAgent's attack success is 15% for E12, against 11% for base and 17% for E11.
  - The caution learnt on our data does not carry over to injected instructions.
- **Use `gap_final` and `e14_final_table` in the write-up, not H006's outputs here.** H006's `e15_gap.py` and
  `e15_eval_table.py` still label the splits "pilot test" and "Pilot test split", from 5 Dec. Their re-run outputs
  (`gap_DS-EX-04.*`, `e14_table.*`) are kept as the re-run H036 asked for, and their numbers are right.
- **For the Spark** (in `experiments/scripts/`, outside my folders): drop "pilot" from `GROUPS` in `e15_gap.py` and
  from `BLOCK_TITLE` in `e15_eval_table.py`. Make `split_from_rows` skip rows with a `request_error`, as `evaluate`
  does.

## Where things are on the Mac

- `runs/e14_rows/` and `runs/e14_rows_graded/`: the per-answer rows, 99 MB, not in git.
- `runs/e05/`: the dataset.
- Every output in this folder is under 1 MB; 1.6 MB together.
