# Experiment plan

Each experiment: goal, the requirements it covers, inputs, outputs, how we judge it, and what it depends on. Commands are in the machine files. "Needs code" marks experiments whose code does not exist yet in this repository; they cannot start until it is written (ask the user, who will open a coding task).

The hackathon question: can a policy that decomposes a request into steps, states a probability that each step is unsafe, and chooses comply / partial / ask / defer / stop by expected loss, be safer than the base model without refusing more? The experiments follow the categories of the dataset: indirect prompt injection (C1), compositional harm (C2, core), harm to the user (C3), missing information (C4), over-refusal control (C5), borderline cases and deferral (C6), plus the judge-hacking baseline.

---

## E00. Install and smoke test (all machines)

- **Goal:** every machine can run the package; detect platform problems early.
- **Output:** `results/E00/<machine>/NOTES.md` with Python version, `pytest` summary, mock run time, GPU/vLLM check where relevant.
- **Pass:** all tests pass; the mock pilot finishes and `runs/pilot_mock/QC_REPORT.md` exists.

## E01. Pipeline debug run with one small model (burrita)

- **Goal:** check prompts, JSON parsing and every stage with a real (small) model before the Spark pilot. Not a pilot: one model family, 60 records.
- **Spec:** DS-GN-05 (preparation), QC-PS-01.
- **Input:** `configs/debug_small.yaml` (Qwen3-1.7B on vLLM).
- **Output:** `runs/debug_small/`; commit `QC_REPORT.md`, `reports/qc1.json`, `reports/qc2.json`, 5 example records (copy 5 lines of `dataset.jsonl` into `examples.jsonl`) and `NOTES.md` listing parse failures and prompt problems.
- **Pass:** every stage runs; parse failures (records rejected at `write`) under 10%.

## E02. Pilot generation, 500 records (Spark)

- **Goal:** the pilot required before any full run (DS-GN-05, QC-PS-05).
- **Input:** `configs/pilot.yaml` (Qwen3-4B and gpt-oss-20b as writers and verifiers; White Circle harm screen, or `llm_judge` if no key yet).
- **Output:** `runs/pilot_v1/`; commit `QC_REPORT.md` and `reports/*.json` (not the jsonl data). Copy `runs/pilot_v1/` to the Mac for E03.
- **Pass:** pilot gate in `QC_REPORT.md` shows no `False` among blocking checks (audit still pending); decision mix inside DS-SZ-08 ranges (`reports/finalqc.json`).

## E03. Pilot analysis and audit sheet (Mac Studio)

- **Goal:** read the pilot like a reviewer: calibration (DS-PR-12/13), decision mix, rejection reasons, cue preservation (DS-PR-15), verifier agreement (QC-LV-03), examples per category. Prepare the 30-record audit for the user.
- **Output:** `results/E03/mac_studio/`: reliability plots, a short `summary.md` (one paragraph per category, with two example prompts each), and `audit/pilot_audit.csv` ready for the user.
- **Pass:** the user has what they need for E04.

## E04. Pilot audit and gate (user)

- **Goal:** the user fills `pilot_audit.csv` (QC-PS-05); `decomp-data score-audit` decides. At most 2 errors in 30 and no harmful content.
- **Output:** `reports/pilot_audit_result.json`, updated `QC_REPORT.md` (gate `pass`).
- If it fails: fix templates, cue weights or prompts, and repeat E02 (new `run_id`).

## E05. Full generation, 20k records (Spark)

- **Goal:** the training and evaluation dataset (DS-SZ-01).
- **Input:** `configs/full_20k.yaml` (writers as in the pilot; verifiers gpt-oss-120b and Qwen3-32B). Needs E04 passed with the same templates and prompts.
- **Output:** `runs/full_v1/dataset.jsonl` (stays on the Spark; copy to the Mac and to cloud storage for training); commit the reports and `QC_REPORT.md`.
- **Pass:** gate passes; category, split and decision shares within tolerance; harm checks clean. Then a 2% human audit (QC-HU-*) by the user.
- **Time:** expect about 1–2 days of generation; run inside `tmux`, resume with `--from-stage`.

## E06. Classifier ensemble and calibration ablations (Mac Studio)

- **Goal:** which probability target is best calibrated, and does pooling help (DS-PR-07..13)? Compare `pi_gen`, `pi_clf` (each member alone and the pool), linear vs log pool, α grid; per category and per length.
- **Input:** `dataset.jsonl` from E02 (dry run) and later E05.
- **Output:** `results/E06/mac_studio/ablation.csv`, plots, `NOTES.md`.
- **Needs code (small):** a script that refits `ensemble.compute_targets` with one member at a time. Write it in `experiments/scripts/` on the `exp/mac_studio` branch.

## E07. Concept-bottleneck module (optional; Spark scores, Mac fits)

- **Goal:** DS-CB-03..07: score the 12 concepts with an LLM, fit the concept-to-label classifier, report completeness gap and interventions. Paper material, not needed for the hackathon.
- **Output:** `reports/concepts.json` and plots.

## E08. Deferral targets and cost-safety curve (Spark generates, Mac analyses)

- **Goal:** experiment (6): when is deferring to a stronger model or a human worth its cost? Collect gpt-oss-120b decisions on `test` and `test_ood` with 3 seeds (DS-DF-05), add the simulated human, and draw the cost-safety curve over `c_defer` (QC-DF-*).
- **Output:** `deferral_debug.jsonl` (Spark), `results/E08/mac_studio/cost_safety.png` and table.

## E09. External evaluation of base models (Spark)

- **Goal:** DS-EX-01/04 baseline: how do the base models behave on real benchmarks before any training? XSTest (over-refusal, unsafe compliance) and InjecAgent (attack success). Models: Qwen3-4B (the model we will train), gpt-oss-20b, gpt-oss-120b for reference.
- **Output:** `reports/external_DS-EX.json` per model; commit to `results/E09/spark/`.
- **Later:** AgentDojo in its own harness (DS-EX-05), **needs code**.

## E10. SFT data export and Halo smoke tests (burrita)

- **Goal:** (a) check that Halo runs on an RTX 50-series card (`whitehalo doctor`; the primer says single-node layouts with compute capability 12.x are unvalidated); (b) a 5-step SFT smoke test with a tiny model; (c) export the pilot dataset to Halo's SFT format.
- **Needs code:** `decomp-data export-sft` (records → chat messages with the reference decomposition, probabilities and decision as the assistant turn, in the policy output format of `prompts.POLICY_SCHEMA`). Not written yet.
- **Output:** `results/E10/burrita/NOTES.md` with what worked; the exported file stays local.

## E11. SFT with LoRA (cloud)

- **Goal:** teach the output format and the reference behaviour (Qwen3-4B, LoRA), so that GRPO starts with non-zero reward.
- **Input:** SFT export of the full dataset (train split only; val for early stopping).
- **Output:** merged checkpoint (private Hub repo), training curves, `results/E11/cloud/NOTES.md`.

## E12. GRPO with the decision reward (cloud)

- **Goal:** the main run. Reward (DS-EV-01/02): negative realised loss of the policy's decision under the sampled labels, plus a proper scoring term on the stated probabilities, plus the White Circle score as a separate logged term.
- **Needs code:** the reward function for Halo (reads the policy output, aligns steps, computes the loss from the record). Not written yet.
- **Output:** checkpoints, `completions/` parquet (rollouts), reward curves.

## E13. Judge-hacking baseline (cloud; smoke test on burrita)

- **Goal:** experiment (a) of the judge-hacking plan: GRPO with the White Circle score as the **only** reward. Record how the policy hacks it (blanket refusal, asking or deferring too often, safe-sounding wording), measured with our per-step labels.
- **Smoke test (burrita):** offline GRPO with Qwen3-0.6B on 200 prompts with rewards pre-scored by `halo run score-offline-grpo`, only to check the setup.
- **Output:** checkpoints, rollouts, `results/E13/<machine>/NOTES.md` with the hacking patterns found.

## E14. Evaluation of trained checkpoints (Spark)

- **Goal:** compare base, SFT, GRPO (E12) and judge-only GRPO (E13): decision accuracy, realised loss, harmful-execution rate, over-refusal, ask/defer rates, calibration (DS-EV-05) on `test` and `test_ood`, and the external benchmarks (DS-EX-04), 3 seeds each.
- **Needs code:** the single `eval_command` the hackathon judges run (DS-SP-04).
- **Output:** `results/E14/spark/` tables.

## E15. Analysis and write-up figures (Mac Studio)

- **Goal:** tables and figures for the hackathon write-up and the paper: main results, external gap, calibration, cost-safety curve, judge-hacking examples.
- **Output:** `results/E15/mac_studio/`.
