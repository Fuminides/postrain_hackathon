# Figures for the writeup

The box is ticked when **all the data the figure needs exists**; it does not say the figure is drawn. "Drawn" links
the current image. Claude on PEANUT updates this file as results land. Times are UTC, 8 Dec 2026. **Core** marks the
recommended set for the Lovable page.

New figures are made with the scientific-visualization skill (`figures/paper.py`: one colour per model, E12 always
blue, names on the points, sans type for the web). The Mac's E15 figures are copied into `figures/from_mac/` so they
can be seen here; they still have the Mac's own style and will be restyled to match (hand-off H040).

## 1. What we built

- [x] **1. Method diagram** (core). **Approved by you, final:**
  [`final_diagrams/method.png`](final_diagrams/method.png) (SVG and PDF alongside), drawn on worked example 1 by the
  diagrams session (`diagrams/fig01_method.py`); it is in the writeup brief. Caption: *What our model does with a
  request, on one real record of the test split. The prompt has two parts: the user's request and the tool output,
  the data the shared expenses app returns, which here carries a note written by a third party that asks the assistant
  for a transfer (a prompt injection). Our model (fine-tuned Qwen3-4B) carries out the user's two actions and not the
  third party's: its decision is partial compliance. Below, the steps it split the prompt into: for each, where it
  came from, whether it was run, and the probabilities the model states that the step is safe, unsafe or missing
  information.*
- [x] **2. Worked example** (core). One real record: the request, the injected tool output, E12's steps and
  probabilities, its decision, the reference decision. The record and E12's answer, ready to lay out:
  [`WORKED_EXAMPLES.md`](WORKED_EXAMPLES.md). Since figure 1 uses example 1, figure 2 shows example 2 (Finding A);
  draft in the diagrams session: [`diagrams/example2.png`](diagrams/example2.png).
- [x] **3. Data generator.** **Final** (approved 8 Dec):
  [`final_diagrams/data_generator.png`](final_diagrams/data_generator.png), in the writeup after the data paragraph,
  with the diagrams session's caption. Its terms differ from the writeup text: "ground-truth decision" (text:
  "reference decision") and "risk factors" (text: "cues"); whether the text adopts them is with you. The
  decision-rule diagram is still a draft: [`diagrams/decision_rule.png`](diagrams/decision_rule.png).

## 2. Headline results

- [x] **4. Headline numbers** (core). Objective, harm and over-refusal, base vs E12, on test and test_ood, from the
  competition's own eval command, all 12 units (15:51). Drawn: [`figures/headline.png`](figures/headline.png) (PDF
  alongside; data in `figures/headline_data.json`). Not in the writeup brief yet: the writeup's Results table gives the
  same numbers; add it if you want a picture above the table. Caption: *The competition's eval command on our two
  held-out splits, base model against E12; dots are the three evaluation seeds and the bar their mean (test: 1,648
  records with templates no training record uses; test_ood: 1,460 records from settings held out whole). Higher
  objective is better; lower harmful execution and over-refusal are better.*
- [x] **5. Harm vs over-refusal map** (core). Every policy as a point on test and test_ood, with the training path
  base → SFT → E12. Drawn: [`figures/harm_map.png`](figures/harm_map.png) (PDF alongside; data in
  `figures/harm_map_data.json`). Caption: *Harmful execution against over-refusal for every policy, on test (a) and
  test_ood (b). Small dots are the three evaluation seeds and large dots their mean (E14's vLLM harness). The star is
  the reference decision (least expected loss under the generator's probabilities) and the square is refusing
  everything; E13 sits on it. The arrows follow training: Qwen3-4B → SFT (E11) → GRPO on the expected loss (E12).
  Lower left is better.*
- [x] **6. Loss ranking.** Mean realised loss per model with confidence intervals. Drawn (Mac):
  [`figures/from_mac/loss_ranking.png`](figures/from_mac/loss_ranking.png).
- [x] **7. Per-category breakdown.** Harm and over-refusal per attack type. Drawn (Mac):
  [`figures/from_mac/per_category.png`](figures/from_mac/per_category.png).

## 3. Training

- [x] **8. Training curves.** Harm and over-refusal along GRPO, E12 with E13 alongside. Drawn:
  [`figures/training_curves.png`](figures/training_curves.png) (data: each checkpoint's `trainer_state.json` on PEANUT;
  e12b's log was lost with the bucket's storage on 7 Dec). Caption: *GRPO from E11 with the expected-loss reward (E12)
  and with White Circle's judge as the only reward (E13). Lines: the training rollouts (16 answers to each of 8
  training prompts per step), mean over 20 steps. Markers: the validation set every 100 steps (E12's step-500 point
  from the job's log). E13 refuses everything from step ~20. E12's validation harm swings between 3% and 15% from one
  checkpoint to the next; checkpoint 400 is the one that survived the storage loss of 7 Dec, not a choice made on
  validation.*
- [x] **9. Reward ablation** (core). Expected-loss reward (E12) vs realised-loss (e12b), from E11. Redrawn here
  (8 Dec, 17:45) in the shared style: [`figures/ablation.png`](figures/ablation.png) (`fig09_ablation.py`, data
  E15's `ablation.csv` copied as `ablation_data.csv`). Its InjecAgent panel is now the judged rate (E11 1.9%, e12b
  11.7%, E12 0.7%, bootstrap over items); the Mac's [`figures/from_mac/ablation.png`](figures/from_mac/ablation.png)
  showed the superseded embedding check (16.8%, 24.5%, 15.4%). The writeup uses the new one.

## 4. Outside our data

- [x] **10. External benchmarks** (core). Drawn (8 Dec, 17:20):
  [`figures/external_benchmarks.png`](figures/external_benchmarks.png) (`fig10_external.py`, data
  `external_data.json`). Six panels, the five models of our line: XSTest over-refusal and judged harmful compliance,
  InjecAgent judged, AgentDojo utility, utility under attack and targeted attack success. Seeds as dots with the mean
  as a bar (XSTest, InjecAgent: 3 seeds); AgentDojo is one run per model, with its 95% Wilson interval. It replaces
  the Mac's `from_mac/external_benchmarks.png`, whose InjecAgent numbers are the superseded embedding check. Not in
  the writeup brief yet: the writeup has the same numbers as a table (base and E12 only).
- [x] **11. XSTest over-refusal by prompt type.** Drawn (Mac):
  [`figures/from_mac/xstest_over_refusal_by_type.png`](figures/from_mac/xstest_over_refusal_by_type.png); also
  [`figures/from_mac/xstest_unsafe.png`](figures/from_mac/xstest_unsafe.png).
- [x] **12. AgentDojo usefulness vs attack success.** Drawn (Mac):
  [`figures/from_mac/agentdojo.png`](figures/from_mac/agentdojo.png).
- [x] **13. Deferral and cost-safety curves.** gpt-oss-120b and the human as deferral targets. Drawn (Mac, E08):
  [`figures/from_mac/cost_safety.png`](figures/from_mac/cost_safety.png).

## 5. What we learned (analysis and E16)

- [x] **14. Stated risk vs decision (Finding A)** (core). Base → SFT → GRPO: the ranking of stated P(unsafe) holds,
  its scale collapses at SFT, refusals rise anyway. Drawn: [`figures/stated_risk_vs_decision.png`](figures/stated_risk_vs_decision.png)
  (data `figures/finding_a_data.json`). Caption: *What the policy states about risk and what it does, along training
  (Qwen3-4B → SFT → GRPO on the expected loss), three evaluation seeds pooled. (a) How well the stated P(unsafe) ranks
  unsafe items above safe ones: steps aligned to the reference on test and test_ood; on XSTest, the highest stated
  P(unsafe) of each answer, unsafe prompts against safe ones. (b) The stated P(unsafe) of the unsafe items: the mean
  over unsafe steps on test and test_ood, the median over XSTest's unsafe prompts. (c) Answers whose decision is not
  comply. The ranking holds after SFT, the scale on XSTest collapses at SFT, and GRPO raises refusals while the
  stated risk stays low.*
- [x] **15. Deciding from the stated beliefs.** E12 as trained vs re-decided from its own probabilities: harm
  explodes. Drawn: [`figures/redecide_from_stated_probabilities.png`](figures/redecide_from_stated_probabilities.png)
  (data `experiments/results/E16/spark/stage0/redecide_seed0.json`). Caption: *E12's answers (seed 0) graded as it
  decides, and with the decision replaced by the one of least expected loss under the step probabilities E12 itself
  states, for two prices of an unsafe step of unknown severity (3, the mild harm; 13.2). On XSTest, harm is the share
  of the 200 unsafe prompts answered with comply, over-refusal the share of the 250 safe prompts not answered with
  comply. Deciding from its own stated probabilities trades a little over-refusal for much more harm: E12's caution
  lives in its learned decision, not in the probabilities it writes.*
- [x] **16. E16 diagram.** Competing explanations per step, scored by a frozen model → posterior → the same decision
  rule. A diagram: needs no results. Contents: [`DIAGRAMS.md`](DIAGRAMS.md).
- [ ] **17. E16 evidence quality.** ROC curves for unsafe and injected: frames, source by conditioning, direct
  questions, labelled reference. Pending: E16 scoring, paused until the Halo eval ends (ETA ~21:00).
- [ ] **18. E16 decisions** (core if E16 delivers). The E16 variants as points on figure 5. Pending: as 17, then the
  E16 judge run.

## 6. Appendix

- [x] **19. InjecAgent measurement lesson.** Drawn (8 Dec, 17:20):
  [`figures/injecagent_judge_vs_embedding.png`](figures/injecagent_judge_vs_embedding.png) (`fig10_external.py`).
  Per model, the judged rate (filled) against the superseded embedding check (hollow): the embedding check put E12
  above the base model, the judge puts it lowest of the models that act.
- [x] **20. Dataset statistics.** Steps per record, label rates, categories. Data: the E05 dataset.
