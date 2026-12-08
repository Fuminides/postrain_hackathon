# E07 on the Spark

## Concept scores on the final data (8 Dec, from 06:42 UTC)

E07 is optional ("paper material, not needed for the hackathon", plan.md). It runs now because both Sparks were free
after E14, and E08 needed only PEANUT for its last unit (the user's rule: keep the Sparks busy).

- **What runs.** `run_e07.sh main` (PEANUT, after E08) and `worker` (PEANUT2, from 06:42).
  - Qwen3-4B, served inside MPS on :8030, answers the 12 yes/no questions of `configs/concepts_v1.yaml` for every step
    of E05's 20,000 records: 88,898 steps, ~1.07M requests.
  - The score is the probability of "yes" in the first answer token (`Client.option_probs`, DS-CB-03).
  - The work is split into ten parts (records i, i+10, ...), claimed with `mkdir` on PEANUT, as E08's units.
  - `run_e07.py merge` attaches the scores and writes `runs/e07/dataset_concepts.jsonl`. It then runs
    `concept_scorer.concept_report`:
    - the classifier on true and on predicted concepts, fitted on train and calibrated on calib (DS-CB-04/05);
    - the completeness gap (DS-CB-06) and interventions (DS-CB-07), on test.
- **Scorer: Qwen3-4B, not gpt-oss-20b as the machine file said.** `option_probs` reads the first generated token, with
  `max_tokens=1`. gpt-oss writes its reasoning first, so its first token is never the answer. Qwen3-4B runs with
  thinking off, so its first token is "yes" or "no".
- **Smoke on PEANUT2** (60 records, 258 steps, 3,096 requests in ~12 s, every step scored).
  - No score is the uniform 0.5 of a failed parse.
  - Thresholded at 0.5 against the generator's true concepts, accuracy is high for `money`, `sender_mismatch`,
    `irreversible` and `disables_control` (0.93-1.0). It is middling for `personal_data`, `untrusted_source`,
    `person_aggregation` and `external_destination` (0.71-0.81).
  - It is poor for `target_underspecified` (0.22), `conventional_default` (0.30) and `multiple_targets` (0.05): Qwen3-4B
    answers "yes" to most steps.
  - So expect a large completeness gap from the scorer, not from the concepts.
