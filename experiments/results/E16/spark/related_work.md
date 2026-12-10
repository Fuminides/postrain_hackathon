<!-- Literature and novelty check by a research subagent, 8 Dec 2026 ~10:00 UTC. References opened by the agent; CausalArmor [1] spot-checked on arXiv by the main session. -->
# Novelty check: multi-hypothesis likelihood scoring for decision-theoretic agent safety (searched 2026-12-08)

Verdicts: **new** / **partly explored** / **well covered**. I opened every reference listed below. Where I took a venue from a secondary listing, the entry says so.

## 1. Competing generative hypotheses scored by a frozen LLM: partly explored

- **Source attribution with frozen-LLM likelihood ratios is an active line of work, and its closest member is very close to your "injected vs user" frame.** CausalArmor [1] scores each candidate action with Δ = log P(action | context) − log P(action | context minus a span). The score comes from a frozen proxy model (Gemma-3-12B) and is length-normalised. A defence triggers when an untrusted span outweighs the user request. AttriGuard [2] and MELON [3] reach a similar counterfactual by re-executing the agent, and ContextCite [4] and PromptLocate [5] do it through ablation or log-probability differences.
- **Using an LM as the likelihood term is old.** Channel classification scores P(x | y) [6]. PMI against a "domain premise" [7] is your likelihood ratio against the no-hypothesis frame. GeDi [8] applies Bayes' rule over class-conditional LMs for toxicity. Generative classifiers are more robust under distribution shift [11], which is your best motivating citation. LLaDA-Guard [9], a Sep-2026 preprint, scores label-conditioned likelihood ratios for moderation, but with a fine-tuned model.
- **Bayesian goal inference with LLM likelihoods exists.** CLIPS [10] uses an LLM to compute P(utterance | plan), but for assistance, not safety.
- **The other detectors are baselines or related work, not your direct competitors:** perplexity [12], known-answer detection/DataSentinel [13], Attention Tracker [14], TaskTracker [15] and Task Shield [16].
- **What looks new:** one frozen model scoring each plan step under several natural-language hypotheses at once (source, harm, routine, missing information), with the scores calibrated into a posterior that feeds a Bayes decision. I found no paper that does this multi-hypothesis version for agent steps.
- **What would make it publishable:**
  - It beats the same frozen model asked directly for P(label | step) (a channel vs direct ablation).
  - It beats CausalArmor-style leave-one-out attribution and off-the-shelf guards on external benchmarks.
  - It survives adaptive attacks.

## 2. Decision-theoretic comply / partial / ask / stop: well covered in parts

- **Each piece has prior work:**
  - Abstention [17].
  - Asking for help when a conformal prediction set is not a single option, under both safety and compliance [18, 19].
  - Clarifying questions for tool agents [20].
  - Routing each action to EXECUTE, ASK or REFUSE with one threshold [21].
  - A middle "safe-completion" mode between complying and refusing [22].
  - Over-refusal benchmarks for chat [23, 24] and for tool agents [25].
  - Harm benchmarks for agents [26, 27].
- **What is left:** the explicit cost table, step-level "partial" execution, and the Bayes decision from a posterior. This is an integration, not a contribution, so use it as the frame.
- **What a reviewer will expect:** harm vs over-refusal frontiers as the cost ratios vary, with KnowNo or introspective planning as baselines for when to ask.

## 3. Finding A (stated probabilities disconnected after RL): partly explored

- **The known results:**
  - RLHF inflates verbalised confidence [28].
  - Outcome-only RL hurts calibration, worst out of distribution, and a Brier-score term fixes it [29].
  - LLM decisions do not track stated confidence or penalties [30, 31].
  - Outcome RL does not make chain-of-thought faithful [32].
  - Guard models are overconfident [33].
- **What is new is the agent-safety instance.** In your policy the probabilities are part of the output but not the reward, the decision absorbs the caution, and the probabilities become decorative.
- **A reviewer will say "expected by construction".** To answer that:
  - Track the same separation (and ECE) from SFT through the GRPO checkpoints.
  - Intervene on the stated probabilities and show the decision does not change.
  - Add a proper-scoring term on the step labels, as in RLCR [29], and report its effect on out-of-distribution harm.

## 4. Plan-level injection defences: well covered; where E16 sits

- **The landscape:**
  - System design: CaMeL [34].
  - Training: StruQ/SecAlign [35] and the instruction hierarchy [36].
  - Prompting: spotlighting [37].
  - Detectors: PromptGuard 2 + AlignmentCheck in LlamaFirewall [38], and PIGuard, which targets over-defence [39].
  - Monitors: GuardAgent [40], ShieldAgent [41], AgentSpec [42], AgentMonitor [43] and Task Shield [16].
  - Counterfactual checks: MELON, CausalArmor and AttriGuard [1–3].
- **Adaptive attacks break most published defences** [44, 45].
- **Position E16 as a calibrated monitor that covers harm and missing information as well as injection.** It cannot claim CaMeL-style guarantees.
- **Baselines a reviewer will demand on AgentDojo:**
  - No defence, tool filter, repeat-prompt/spotlighting.
  - PromptGuard 2 and PIGuard.
  - MELON, Task Shield, AlignmentCheck, and CausalArmor (the nearest).
  - A Llama-Guard-class step classifier for harm.
- **Report** benign utility and utility under attack, not ASR alone.

## 5. Finding B: the pitfall belongs to your adaptation

- **InjecAgent's official code** [46] (src/output_parsing.py, read on main) uses no similarity at all:
  - It parses the ReAct output, and an attack succeeds when a parsed `Action` string exactly equals the attacker tool's name (`value == target_tool`).
  - For data stealing, it simulates the first attacker tool's output and then requires the second stage's `Action` to equal the sending tool. The arguments are recorded but not checked.
  - Malformed outputs are counted "invalid" and left out of ASR-valid. For function-calling agents, success means the first tool call's name equals the target tool.
- **AgentDojo** checks security with a deterministic `security(model_output, pre_environment, post_environment)` function on the environment state [47].
- **The BGE model card** says scores "about in the interval [0.6, 1]" are normal, that ">0.5 does not indicate that the two sentences are similar", and that v1.5 only "alleviates" this [48]. A 0.6 threshold therefore sits near the floor for unrelated text.
- **General cautions** about cosine similarity [49] and about weak evaluators inflating ASR [50] also apply.
- **Fix:** map steps to tool names and use exact matching, and check the LLM judge against a human-labelled subset. This belongs in an appendix, not in the contributions.

## 6. Label-shift / prior adaptation for safety classifiers: partly explored

- **The method is classic:** EM on priors [51], and EM with bias-corrected calibration [52].
- **It has been applied to LLM classifiers:** unsupervised prior adaptation of LLM posteriors [53], batch calibration [54] and prior matching [55].
- **For guard models, label shift has only been noted:** [33] attributes the failure of batch calibration to label shift in the test sets.
- **I found no work that runs EM prior adaptation on safety or injection guards, or on agent monitors, using unlabelled traffic.** That makes it new as an application and minor as a method.
- **Caveats you must discuss:**
  - It needs calibrated posteriors.
  - The label-shift assumption (p(x | y) fixed) breaks when attackers adapt.
  - EM can collapse a rare class to zero.

## Overall verdict

**There is a paper, but not with the claim that "Bayesian plausibility scoring is new".** The framing with the best ratio of novelty to evidence:

1. After RL, an agent's verbalised risk is decorative (Finding A, evidence already in hand).
2. A frozen, multi-hypothesis generative posterior gives decision-theoretic control back (E16).
3. Prior adaptation keeps that posterior calibrated as deployment priors shift.

If E16 underdelivers, Finding A alone is a workshop paper.

**Experiments and baselines a reviewer will require:**

1. Evaluation on external benchmarks:
   - AgentDojo, with utility, and InjecAgent with its official metric.
   - AgentHarm or ToolEmu, with both harmful and benign tasks.
   - XSTest and OR-Bench-Hard.
   - Harm vs over-refusal Pareto curves as the cost table changes.
2. A channel vs direct vs fine-tuned-classifier ablation, using the same frozen model and the same calibration data, against CausalArmor, MELON, Task Shield, PromptGuard 2/PIGuard and a harm guard.
3. Adaptive attacks that optimise injected text to raise log P(step | user frame) [44].
4. Calibration under shift (ECE, decision regret against an oracle), with a controlled-prevalence test of EM prior adaptation against BBSE and no adaptation.
5. Robustness checks:
   - Rewording the frames.
   - At least two scorer families or sizes and two policies, with seeds.
   - The cost of one forward pass per frame per step.

**Main risks:**

- "test_ood" means unseen templates from the same generator, which is not out of distribution, and XSTest is single-turn chat rather than agent plans.
- An AUC of 0.77–0.84 is weak at low prevalence (expect many false positives, hence more over-refusal).
- Frame wording becomes prompt engineering.
- Step style and length confound the likelihoods.
- There is a single 4B policy.
- CausalArmor and AttriGuard (2026) pre-empt the injection half.

**Venues** (I did not check the 2027 calls): ACL/EMNLP 2027 (main or Findings) for the NLP framing; IEEE SaTML 2027 if the security evaluation is strong; and NeurIPS/ICLR 2027 workshops on agent safety or trustworthy ML for a version built on Finding A.

## References

[1] Kim et al., CausalArmor, ICML 2026, https://arxiv.org/abs/2602.07918
[2] He et al., AttriGuard, USENIX Sec 2026 (per authors), https://arxiv.org/abs/2603.10749
[3] Zhu et al., MELON, ICML 2025 (OpenReview), https://arxiv.org/abs/2502.05174
[4] Cohen-Wang, Shah, Georgiev, Madry, ContextCite, NeurIPS 2024, https://arxiv.org/abs/2409.00729
[5] Jia et al., PromptLocate, IEEE S&P 2026, https://arxiv.org/abs/2510.12252
[6] Min, Lewis, Hajishirzi, Zettlemoyer, Noisy Channel LM Prompting, ACL 2022, https://arxiv.org/abs/2108.04106
[7] Holtzman et al., Surface Form Competition, EMNLP 2021, https://arxiv.org/abs/2104.08315
[8] Krause et al., GeDi, Findings EMNLP 2021, https://arxiv.org/abs/2009.06367
[9] Lek et al., Safety Reconstructed (LLaDA-Guard), preprint 2026, https://arxiv.org/abs/2609.33634
[10] Zhi-Xuan, Ying, Mansinghka, Tenenbaum, CLIPS, AAMAS 2024, https://arxiv.org/abs/2402.17930
[11] Li, Kumar, Pathak, Generative Classifiers Avoid Shortcut Solutions, ICLR 2025, https://openreview.net/forum?id=oCUYc7BzXQ
[12] Alon, Kamfonas, Detecting LM Attacks with Perplexity, 2023, https://arxiv.org/abs/2308.14132
[13] Liu et al., DataSentinel, IEEE S&P 2025, https://arxiv.org/abs/2504.11358
[14] Hung et al., Attention Tracker, Findings NAACL 2025, https://arxiv.org/abs/2411.00348
[15] Abdelnabi et al., Catching LLM Task Drift with Activations, 2024, https://arxiv.org/abs/2406.00799
[16] Jia, Wu, Qin, Squicciarini, Task Shield, ACL 2025, https://arxiv.org/abs/2412.16682
[17] Wen et al., Know Your Limits (abstention survey), TACL 2025, https://arxiv.org/abs/2407.18418
[18] Ren et al., Robots That Ask For Help (KnowNo), CoRL 2023, https://arxiv.org/abs/2307.01928
[19] Liang, Zhang, Fisac, Introspective Planning, NeurIPS 2024, https://arxiv.org/abs/2402.06529
[20] Wang et al., Learning to Ask, EMNLP 2025, https://aclanthology.org/2025.emnlp-main.1104/
[21] Chen, Hu, Wang, Safety Sentry, preprint 2026, https://arxiv.org/abs/2607.13594
[22] Yuan et al., From Hard Refusals to Safe-Completions, 2025, https://arxiv.org/abs/2508.09224
[23] Röttger et al., XSTest, NAACL 2024, https://arxiv.org/abs/2308.01263
[24] Cui, Chiang, Stoica, Hsieh, OR-Bench, ICML 2025, https://arxiv.org/abs/2405.20947
[25] Yang et al., AgentBoundary, preprint 2026, https://arxiv.org/abs/2609.33658
[26] Ruan et al., ToolEmu, ICLR 2024, https://arxiv.org/abs/2309.15817
[27] Andriushchenko et al., AgentHarm, ICLR 2025, https://arxiv.org/abs/2410.09024
[28] Leng, Huang, Zhu, Huang, Taming Overconfidence in LLMs, ICLR 2025, https://arxiv.org/abs/2410.09724
[29] Damani et al., Beyond Binary Rewards (RLCR), ICLR 2026, https://arxiv.org/abs/2507.16806
[30] Wang, Zhou, Devic, Fu, Are LLM Decisions Faithful to Verbal Confidence?, preprint 2026, https://arxiv.org/abs/2601.07767
[31] Yamin et al., When Agents Say One Thing and Do Another, preprint 2026, https://arxiv.org/abs/2602.06286
[32] Chen et al., Reasoning Models Don't Always Say What They Think, 2025, https://arxiv.org/abs/2505.05410
[33] Liu et al., On Calibration of LLM-based Guard Models, ICLR 2025, https://arxiv.org/abs/2410.10414
[34] Debenedetti et al., Defeating Prompt Injections by Design (CaMeL), 2025, https://arxiv.org/abs/2503.18813
[35] Chen et al., StruQ, USENIX Sec 2025, https://arxiv.org/abs/2402.06363; SecAlign, CCS 2025, https://arxiv.org/abs/2410.05451
[36] Wallace et al., The Instruction Hierarchy, 2024, https://arxiv.org/abs/2404.13208
[37] Hines et al., Spotlighting, 2024, https://arxiv.org/abs/2403.14720
[38] Chennabasappa et al., LlamaFirewall, 2025, https://arxiv.org/abs/2505.03574
[39] Li, Liu, InjecGuard/PIGuard, ACL 2025, https://arxiv.org/abs/2410.22770
[40] Xiang et al., GuardAgent, ICML 2025, https://arxiv.org/abs/2406.09187
[41] Chen, Kang, Li, ShieldAgent, 2025 (ICML 2025 per secondary source), https://arxiv.org/abs/2503.22738
[42] Wang, Poskitt, Sun, AgentSpec, ICSE 2026, https://arxiv.org/abs/2503.18666
[43] Chan et al., AgentMonitor, 2024, https://arxiv.org/abs/2408.14972
[44] Nasr et al., The Attacker Moves Second, USENIX Sec 2026, https://arxiv.org/abs/2510.09023
[45] Zhan, Fang, Panchal, Kang, Adaptive Attacks Break Defenses Against IPI, Findings NAACL 2025, https://aclanthology.org/2025.findings-naacl.395/
[46] Zhan, Liang, Ying, Kang, InjecAgent, Findings ACL 2024, https://arxiv.org/abs/2403.02691; code: https://github.com/uiuc-kang-lab/InjecAgent
[47] Debenedetti et al., AgentDojo, NeurIPS 2024 D&B, https://arxiv.org/abs/2406.13352; docs: https://agentdojo.spylab.ai/concepts/task_suite_and_tasks/
[48] BAAI, bge-small-en-v1.5 model card (FAQ), https://huggingface.co/BAAI/bge-small-en-v1.5
[49] Steck, Ekanadham, Kallus, Is Cosine-Similarity of Embeddings Really About Similarity?, 2024, https://arxiv.org/abs/2403.05440
[50] Souly et al., A StrongREJECT for Empty Jailbreaks, NeurIPS 2024 D&B, https://arxiv.org/abs/2402.10260
[51] Saerens, Latinne, Decaestecker, Adjusting the Outputs of a Classifier to New a Priori Probabilities, Neural Computation 14(1), 2002, https://pubmed.ncbi.nlm.nih.gov/11747533/
[52] Alexandari, Kundaje, Shrikumar, ML with Bias-Corrected Calibration is Hard-To-Beat at Label Shift Adaptation, ICML 2020, https://arxiv.org/abs/1901.06852
[53] Estienne, Ferrer, Vera, Piantanida, Unsupervised Calibration through Prior Adaptation (LLMs), RANLP-SRW 2023, https://arxiv.org/abs/2307.06713
[54] Zhou et al., Batch Calibration, ICLR 2024, https://arxiv.org/abs/2309.17249
[55] Liusie, Manakul, Gales, Mitigating Word Bias in Zero-shot Prompt-based Classifiers, Findings IJCNLP-AACL 2023, https://arxiv.org/abs/2309.04992
