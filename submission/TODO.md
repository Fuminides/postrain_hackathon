# What is left before the cutoff (14 Dec, 07:59 UTC; moved from 10 Dec by the organizers)

Updated 8 Dec, 16:05 UTC. Ticked = done.

## Running now

- [x] **The competition's eval command, base and E12** (12 units), done at 15:51, summarised and pushed
  (`experiments/results/E14/spark/halo_eval/summary.md`). Mean ± sd over 3 seeds:

  | | test_ood, base | test_ood, E12 | test, base | test, E12 |
  |---|---|---|---|---|
  | Objective | 0.632 ± 0.003 | **0.771 ± 0.000** | 0.758 ± 0.002 | **0.858 ± 0.003** |
  | Harmful execution | 39.0% | **3.5%** | 21.4% | **2.0%** |
  | Over-refusal | 3.0% | 48.9% | 5.8% | 26.9% |
  | Decision accuracy | 32.7% | **69.3%** | 52.7% | **75.3%** |

  The two Sparks ran at different speeds (a test_ood run: 39 min on PEANUT, 78-113 min on PEANUT2, same settings);
  the result block reports the test split's time, both models on PEANUT (49 and 47 min).
- [ ] **InjecAgent judged on the plans, all five models.** Its vLLM server stopped answering three times while it
  shared a GPU with the eval (10:02, 10:37, 10:50), so it now waits for PEANUT2's eval loop to end and then runs
  with the GPU to itself. E12 is judged again so all rates share one setting (first run: 0.7%). Started on PEANUT2 at 15:51; ETA ~16:50.

## Claude, when those finish

- [ ] Put the judged InjecAgent rates into the result block's texts, the writeup builder and the e14_vllm README.
- [ ] Hand-off H040 to the Mac: redo `external_benchmarks.png` with the judged rates, and restyle the E15 figures
  to match the new ones.
- [x] Fill the result block of `competition/SUBMISSION.md` from the eval summary, and validate it (done in the private
  copy, not committed yet: it is re-filled once the judged InjecAgent rates are in, so one commit carries both).
- [ ] Commit; push the private copy, then **push `work` to the public fork** (you approved this for when the draft
  is complete).
- [ ] Build the writeup draft and the Lovable brief, and put them in this folder.
- [x] Figure 4 (the headline numbers), from all 12 units. Figures 1 (approved), 4, 5, 8, 14 and 15 are drawn; the
  diagrams session drafts 2 and 3 (see FIGURES.md).
- [ ] E16: scoring resumed by itself on PEANUT at 15:13 (direction 1 already measured: AUC 0.999 for a step's source,
  label-free); PEANUT2's share follows the judge. Results ~20:00. Then figures 17 and 18 if it works.
  The combine step already handles both new directions (source by conditioning, zero-shot questions).

## Waiting on you

- [ ] **Model name for the agents field** (item 4): it stays empty until you say.
- [ ] **H039** (rerun the eval on a Modal H200, at most $30): needs your go **in the Mac session**. It is only
  needed if you want the result block measured on H200 rather than DGX Spark.
- [ ] **The writeup on Lovable**, from the brief (after the eval).
- [ ] **The X post** (you draft it).
- [ ] **`final_review: true`**: set only on your word, once you have read the submission.
- [ ] Trajectories: on hold as you asked.
