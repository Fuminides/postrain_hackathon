# What is left before the cutoff (10 Dec, 22:59 UTC)

Updated 8 Dec, 11:25 UTC. Ticked = done.

## Running now

- [ ] **The competition's eval command, base and E12** (12 units: 2 models × test, test_ood × 3 seeds), on both
  Sparks. 3 done at 11:21 (base test s0: objective 0.756; E12 test_ood s0: 0.770; E12 test s0: 0.855, harm 2.2%,
  over-refusal 27.1%, in line with E14's 0.856 / 1.9% / 27.2%), 2 running. ETA ~15:30-16:00.
  - Twice at 09:23 and 10:29, the unit E12 test s0 died on PEANUT. Since then nothing else shares PEANUT's GPU.
- [ ] **InjecAgent judged on the plans, all five models.** Its vLLM server stopped answering three times while it
  shared a GPU with the eval (10:02, 10:37, 10:50), so it now waits for PEANUT2's eval loop to end and then runs
  with the GPU to itself. E12 is judged again so all rates share one setting (first run: 0.7%). ETA ~16:30-17:00.

## Claude, when those finish

- [ ] Put the judged InjecAgent rates into the result block's texts, the writeup builder and the e14_vllm README.
- [ ] Hand-off H040 to the Mac: redo `external_benchmarks.png` with the judged rates, and restyle the E15 figures
  to match the new ones.
- [ ] Fill the result block of `competition/SUBMISSION.md` from the eval summary, and validate it.
- [ ] Commit; push the private copy, then **push `work` to the public fork** (you approved this for when the draft
  is complete).
- [ ] Build the writeup draft and the Lovable brief, and put them in this folder.
- [ ] Figures 4, 8, 14 and 15, and the diagrams 1, 2, 3 and 16 (see FIGURES.md). Figure 5 is done.
- [ ] Resume E16 on both Sparks once the eval is done (~19:00 for its results). Then figures 17 and 18 if it works.

## Waiting on you

- [ ] **Model name for the agents field** (item 4): it stays empty until you say.
- [ ] **H039** (rerun the eval on a Modal H200, at most $30): needs your go **in the Mac session**. It is only
  needed if you want the result block measured on H200 rather than DGX Spark.
- [ ] **The writeup on Lovable**, from the brief (after the eval).
- [ ] **The X post** (you draft it).
- [ ] **`final_review: true`**: set only on your word, once you have read the submission.
- [ ] Trajectories: on hold as you asked.
