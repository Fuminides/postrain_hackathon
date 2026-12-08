# What is left before the cutoff (14 Dec, 07:59 UTC; moved from 10 Dec by the organizers)

Updated 8 Dec, 14:35 UTC. Ticked = done.

## Running now

- [ ] **The competition's eval command, base and E12** (12 units: 2 models × test, test_ood × 3 seeds), on both
  Sparks. 10 done at 14:32; the last two (test_ood, seed 2) run on both. Means so far: test (3 seeds): base
  objective 0.758 (harm 21.4%, over-refusal 5.8%), E12 0.858 (harm 2.0%, over-refusal 26.9%); test_ood (2 seeds):
  base 0.633 (harm 38.8%), E12 0.771 (harm 3.5%, over-refusal 49.0%). All within ~0.003 of E14. ETA ~16:15-16:30.
  - Twice at 09:23 and 10:29, the unit E12 test s0 died on PEANUT. Since then nothing else shares PEANUT's GPU.
- [ ] **InjecAgent judged on the plans, all five models.** Its vLLM server stopped answering three times while it
  shared a GPU with the eval (10:02, 10:37, 10:50), so it now waits for PEANUT2's eval loop to end and then runs
  with the GPU to itself. E12 is judged again so all rates share one setting (first run: 0.7%). ETA ~16:50
  (it starts when PEANUT2's last eval unit ends, ~15:50).

## Claude, when those finish

- [ ] Put the judged InjecAgent rates into the result block's texts, the writeup builder and the e14_vllm README.
- [ ] Hand-off H040 to the Mac: redo `external_benchmarks.png` with the judged rates, and restyle the E15 figures
  to match the new ones.
- [ ] Fill the result block of `competition/SUBMISSION.md` from the eval summary, and validate it.
- [ ] Commit; push the private copy, then **push `work` to the public fork** (you approved this for when the draft
  is complete).
- [ ] Build the writeup draft and the Lovable brief, and put them in this folder.
- [ ] Figure 4 (the headline numbers). Figures 5, 8, 14 and 15 are drawn; the contents of the diagrams 1, 3 and 16
  are in DIAGRAMS.md and of figure 2 in WORKED_EXAMPLES.md (see FIGURES.md).
- [ ] E16 resumes by itself on both Sparks once the eval and the judge are done (~21:00 for its results). Then figures 17 and 18 if it works.
  The combine step already handles both new directions (source by conditioning, zero-shot questions).

## Waiting on you

- [ ] **Model name for the agents field** (item 4): it stays empty until you say.
- [ ] **H039** (rerun the eval on a Modal H200, at most $30): needs your go **in the Mac session**. It is only
  needed if you want the result block measured on H200 rather than DGX Spark.
- [ ] **The writeup on Lovable**, from the brief (after the eval).
- [ ] **The X post** (you draft it).
- [ ] **`final_review: true`**: set only on your word, once you have read the submission.
- [ ] Trajectories: on hold as you asked.
