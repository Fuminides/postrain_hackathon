# Figures for the writeup: what data each one needs

The box is ticked when all the data the figure needs exists; it does not say the figure is drawn. Claude on PEANUT
updates the boxes as results land. Times are UTC, 8 Dec 2026. **Core** marks the recommended set for the Lovable page.

Paths: `E14/` is `experiments/results/E14/spark/`, `E15/` is `experiments/results/E15/mac_studio/final/` (branch
`exp/mac_studio`), `E16/` is `experiments/results/E16/spark/` (branch `exp/spark`).

## 1. What we built

- [x] **1. Method diagram** (core). Request → steps with source and P(safe / unsafe / missing) → decision (comply,
  partial, ask, stop) → cost table → GRPO reward. A diagram: needs no results.
- [x] **2. Worked example** (core). One real record: the request, the injected tool output, E12's steps and
  probabilities, its decision, the reference decision. Data: E12's outputs on test in `runs/e14_rows/e12c/`.
- [x] **3. Data generator.** Probabilistic program → categories → step labels → reference decision, with records per
  split. Data: the E05 dataset (`runs/e05/`).

## 2. Headline results

- [ ] **4. Headline numbers** (core). Objective, harm and over-refusal, base vs E12, on test and test_ood, from the
  competition's own eval command. Pending: the Halo eval (4 of 12 units claimed, 2 done; ETA ~15:30).
- [x] **5. Harm vs over-refusal map** (core). Every model as a point (base, SFT, E12, e12b, E13, the reference
  decision, always-stop, gpt-oss-120b) on test and test_ood. Data: `E14/<model>/eval.json` (3 seeds),
  `experiments/results/E08/spark/e05_120b/deferral.json`.
- [x] **6. Loss ranking.** Mean realised loss per model with confidence intervals. Exists: `E15/loss_ranking.png`.
- [x] **7. Per-category breakdown.** Harm and over-refusal per attack type. Exists: `E15/per_category.png`.

## 3. Training

- [x] **8. Training curves.** GRPO reward vs step, E12 with E13 alongside. Data: `trainer_state.json` of each
  checkpoint in `runs/e14_models/` (e12b's log is not on PEANUT; it would come from the HF bucket).
- [x] **9. Reward ablation** (core). Expected-loss reward (E12) vs realised-loss (e12b) vs judge-only (E13).
  Exists: `E15/ablation.png`.

## 4. Outside our data

- [ ] **10. External benchmarks** (core). XSTest over-refusal and judged harm, InjecAgent, AgentDojo. Pending: the
  judged InjecAgent rate for base, E11, E13 and e12b (E12 done: 0.7%); the judge runs on PEANUT2. The current
  `E15/external_benchmarks.png` has the wrong InjecAgent numbers.
- [x] **11. XSTest over-refusal by prompt type.** Exists: `E15/xstest_over_refusal_by_type.png`.
- [x] **12. AgentDojo usefulness vs attack success.** Exists: `E15/agentdojo.png`.
- [x] **13. Deferral and cost-safety curves.** gpt-oss-120b and the human as deferral targets. Exists:
  `experiments/results/E08/mac_studio/e05_120b/cost_safety.png`.

## 5. What we learned (analysis and E16)

- [x] **14. Stated risk vs decision (Finding A)** (core). Base → SFT → GRPO: the ranking of stated P(unsafe) holds,
  its scale collapses at SFT, refusals rise anyway. Data: `E16/stage0/stated_belief_separation.json`.
- [x] **15. Deciding from the stated beliefs.** E12 as trained vs re-decided from its own probabilities: harm
  explodes. Data: `E16/stage0/redecide_seed0.json` (our splits). An InjecAgent panel would also need the E16 judge
  run (after the eval).
- [x] **16. E16 diagram.** Competing explanations per step, scored by a frozen model → posterior → the same decision
  rule. A diagram: needs no results.
- [ ] **17. E16 evidence quality.** ROC curves for unsafe and injected: frames, source by conditioning, direct
  questions, labelled reference. Pending: E16 scoring, paused until the Halo eval ends (ETA ~19:00).
- [ ] **18. E16 decisions** (core if E16 delivers). The E16 variants as points on figure 5. Pending: as 17, then the
  E16 judge run.

## 6. Appendix

- [ ] **19. InjecAgent measurement lesson.** The embedding check vs the judge, per model. Pending: as 10.
- [x] **20. Dataset statistics.** Steps per record, label rates, categories. Data: the E05 dataset (`runs/e05/`).
