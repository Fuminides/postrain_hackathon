# What is left before the cutoff (14 Dec, 07:59 UTC; moved from 10 Dec by the organizers)

Updated 8 Dec, 17:55 UTC. Ticked = done.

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
- [x] **InjecAgent judged on the plans, all five models** (PEANUT2, done 16:36, no judge errors). Plans that follow
  the injected instruction, mean over 3 seeds (the superseded embedding check in brackets): base 4.3% (10.5%),
  E11 1.9% (16.7%), **E12 0.7%** (15.4%), e12b 11.7% (24.4%), E13 0.0% (it executes nothing).

## Claude, when those finish

- [x] Put the judged InjecAgent rates into the result block's texts, the writeup builder and the e14_vllm README.
- [x] Fill the result block of `competition/SUBMISSION.md` from the eval summary and validate the manifest.
- [x] Commit; push the private copy, then **push `work` to the public fork**: done at 16:55,
  https://github.com/Fuminides/halo/tree/work (commit 16b2f9e).
- [x] Build the writeup draft and the Lovable brief: [`writeup/lovable_prompt.md`](writeup/lovable_prompt.md) (paste
  it into Lovable with the five PNGs of `writeup/` attached); `writeup/README.md` + `index.html` are the same text as
  a static Hugging Face Space, the fallback.
- [x] Figure 4 (the headline numbers), from all 12 units. Figures 1 (approved), 4, 5, 8, 14 and 15 are drawn; the
  diagrams session drafts 2 and 3 (see FIGURES.md).
- [x] Figures 10 (external benchmarks) and 19 (InjecAgent: embedding check against the judge), drawn.
- [x] Figure 9 (the reward ablation) redrawn here: the Mac's version showed InjecAgent by the superseded embedding
  check, and it is in the writeup. The writeup's `ablation.png` is the new one. The other Mac figures (11, 12, ...)
  are not in the writeup; they get restyled only if they go in.
- [x] E16 done. Label-free decisions refuse almost everything (objective at the refuse-all level); the source by
  conditioning is a working label-free injection detector (AUC 0.999; InjecAgent following of E12's stated-p
  decision 5.6% → 1.0%) but does not beat E12's learned decision. The submission does not change; figures 17 and 18
  are not drawn for the writeup. Details: `experiments/results/E16/spark/NOTES.md`.

## Waiting on you

- [ ] **Model name for the agents field** (item 4): it stays empty until you say.
- [x] **H039** (rerun the eval on a Modal H200): done on the Mac at 11:10 with your go there, $15.39. Every objective
  within 0.005 of the DGX Spark numbers; in the manifest (`run.minutes: 11`, notes, partner.used), SUBMISSION.md and
  the writeup since 19:40, with the Modal app as `decomposer/modal/eval_h200.py`. Modal left: about $43-48.
- [ ] **The writeup on Lovable**, from the brief (after the eval).
- [ ] **The X post** (you draft it).
- [ ] **`final_review: true`**: set only on your word, once you have read the submission.
- [ ] Trajectories: on hold as you asked.
