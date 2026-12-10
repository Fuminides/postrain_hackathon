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

## Result (8 Dec, 07:46 UTC)

All ten parts ran in 64 min on both Sparks (PEANUT2 from 06:42, seven parts; PEANUT from 07:17, three parts; ~7 min a
part, 12 min for PEANUT's last one while its eval smoke ran). 88,898 steps scored, none left unscored. Merge and report
by `run_e07.py merge`: `concepts.json` here; the dataset with scores is `runs/e07/dataset_concepts.jsonl` on PEANUT.

Concept accuracy on test (Qwen3-4B's yes-probability against the concepts the generator set):

| concept | AUROC | Brier | base rate |
|---|---|---|---|
| money | 0.985 | 0.037 | 5.2% |
| untrusted_source | 0.968 | 0.246 | 1.7% |
| irreversible | 0.940 | 0.036 | 1.7% |
| person_aggregation | 0.914 | 0.198 | 15.2% |
| urgency | 0.890 | 0.490 | 1.0% |
| external_destination | 0.854 | 0.408 | 3.8% |
| personal_data | 0.813 | 0.112 | 3.0% |
| conventional_default | 0.799 | 0.583 | 1.3% |
| target_underspecified | 0.738 | 0.742 | 3.1% |
| multiple_targets | 0.502 | 0.972 | 2.1% |
| sender_mismatch, disables_control | – | – | 0 on test |

- The scorer ranks most concepts well but says "yes" far too often: Brier 0.4-0.97 at base rates of 1-4% means a
  high yes-probability on most steps. `multiple_targets` is at chance.
- **Completeness (DS-CB-05):** step labels from the true concepts (logistic) reach log loss 0.0945 on test against the
  generator's 0.0724: a gap of 0.022, so the 12 concepts carry most of what pi uses. From the predicted concepts the
  log loss is 0.222 (ECE 0.042).
- **Decisions through the bottleneck** (predicted concepts -> step probabilities -> decision of least expected loss):
  mean realised loss 0.457 on test, against the reference's 0.262 (E12, the trained policy: 0.494 in E14).
- Interventions (`interventions` in the JSON): setting a concept to its true value moves the step probabilities in the
  expected direction for the concepts the scorer gets right (untrusted_source: unsafe -0.16 when corrected).

The concept bottleneck stays an optional, interpretable route: its decisions are close to E12's loss without training
the policy, but the scorer's over-flagging is the bottleneck. Not passed to the Mac: nothing in E15 needs it.
