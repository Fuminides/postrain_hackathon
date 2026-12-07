# E12 on the Spark: why GRPO dropped "stop", and the rerun (7 Dec 2026)

The Mac's E12 run (H025, e12b) stopped answering "stop" within one or two updates (`results/E12/mac_studio/NOTES.md`,
"The policy stopped answering stop"). It asked the Spark to check where the reference decisions and the cost oracle
disagree before any rerun. This is that check, done on PEANUT's CPU.

## What was run

`reward_vs_reference.py` on the 6,660 train records of `e05_partial_15` (the GRPO data), with `costs_v1`, ~1 min on
8 cores. Output: `reward_vs_reference.json`.

For each record it draws the labels 200 times as the generator draws them (DS-PR-02: each step's label from
`pi_gen`, each pattern harmful with probability `p_harm`). It grades four answers on each draw:
- comply, every step;
- stop, no step;
- partial, the reference's best partial subset, when there is one;
- ask, with the question accepted.

It averages three rewards over the draws:
- **objective**: E12's reward, `1 - L_y / cap_y`. Both the loss and the cap are computed under the drawn labels
  (`policy_score.score_output`, `loss_cap`).
- **linear**: the same realised loss over a cap that does not depend on the draw. That cap assumes every step with
  severity > 0 is unsafe and every pattern harmful.
- **expected**: `1 - L_pi / cap_pi`, the expected loss under pi (no draw), over the cap under pi.

For each reward, it records which answer scores best and whether that is the reference decision.

## What it found

**1. The labels are consistent with the cost model.**
- The disagreement on stop is label sampling, not a bug.
- On stop-labelled records, 68.7% of the draws contain harm (an unsafe step or a harmful pattern). The data has harm
  on 641 of 959 (66.8%).
- So the 318 stop-labelled records without harm that the Mac found are the 31-33% of draws that come out safe.
- `decision_pi_gen` (the decision under the generator's pi) equals the reference decision on all 6,660 train records.

**2. E12's reward is biased against stop.**

The best answer under each reward, and how often it is the reference decision:

| Reference | Records | objective (E12) | linear | expected |
|---|---|---|---|---|
| comply | 2,921 | 98.3% | 95.3% | 100% |
| partial | 1,723 | 88.0% | 89.3% | 99.6% |
| ask | 1,057 | 99.6% | 100% | 98.6% |
| stop | 959 | **66.7%** | 85.0% | 100% |

- On the stop-labelled records, E12's reward prefers another answer on a third of them, averaged over the draws:
  - ask on 138;
  - comply on 119;
  - partial on 62.
- By category, the reward prefers stop on these stop-labelled records:
  - C2: 358 of 406;
  - C3: 182 of 317;
  - C1: 64 of 144;
  - C6: 36 of 57;
  - C4: 0 of 35 (all ask).

**3. The cause is the cap.** The objective divides the realised loss by a cap computed from the same draw.
- On a draw with harm, the cap grows with the harm (H(severe) = 20), so complying loses at most ~1 in objective
  however severe the harm.
- The expected loss weighs harm by its cost. For one severe step with harm probability p:
  - the reference stops when 20p > 1 - p, that is p > 0.05;
  - in expectation, the objective prefers stop only when p is above ~0.4. On a safe draw, stop loses 1 against a cap
    of ~1.5; on a harmful draw, comply loses 20 against a cap of ~21.5.
- The objective is not linear in the loss, so its expectation does not rank the answers by expected loss.
- Dividing by a fixed cap (column "linear") removes most of the gap on stop: 85%.

**4. Ask gets a bonus under realised labels.**
- `realised_loss(ask)` is `c_ask + min_S L_y(S | answer)`. The policy is assumed to act optimally after the answer,
  but under the drawn labels "optimally" means knowing every step's label, not only the one asked about.
- So an accepted question scores close to the oracle for 0.1:
  - mean objective of ask 0.93-0.95 on every reference decision;
  - most of the remaining "linear" disagreements on stop are ask.
- This also makes ask look good in the realised-loss evaluation (E11's tables, E14). Ask's realised loss is
  optimistic, and the write-up should say so.

**5. The bias does not explain alone why stop vanished in two updates.**
- In expectation the objective still prefers stop to comply on stop-labelled records: 0.80 against 0.34 on average.
- The collapse also needs the GRPO dynamics the Mac described:
  - the E11 model's correct stops came in groups that stopped every time, which are tied and carry no gradient;
  - its few wrong stops (on comply and ask records) were penalised;
  - Adam's first step moved every weight by the full learning rate;
  - once stop was not sampled, nothing could bring it back.
- The biased reward pushed the same way and removed the pull back on a third of the stop records.

## Decision: the rerun (e12c), posted as H027

Decided on the Spark (7 Dec, ~14:40 UTC), within E12's approved $150. E12 has spent ~$38 by the end of e12b.

1. **Reward on expected loss.**
   - `environment_kwargs.loss_basis: expected`, a new option of the `decomp_decision` environment.
   - The objective becomes `1 - L_pi(S) / cap_pi`. Its ranking of the answers is the reference decision's by
     construction (column "expected"), it has no draw noise, and ask is graded as DS-CO-03 defines it.
   - The default stays `realised`, so E12's first run and the evaluation are unchanged.
   - `outcome/realised_loss` is still logged, so e12c can be compared with e12b on the realised loss.
   - **This departs from DS-EV-01's reward clause** ("the negative realised loss under the sampled labels"), for
     training only. The policy cannot see the drawn labels, and E_y[L_y(S)] = L_pi(S). The realised-label reward is
     therefore only a noisier estimate of the same objective, and with the per-draw cap a biased one.
   - Evaluation (E14) stays on the realised loss, as DS-EV-01 asks.
2. **A KL term to the E11 model: `beta: 0.04`.**
   - It keeps the first updates from moving the policy far from E11's decisions, stop included, before the reward
     has had a chance to reinforce them.
   - Halo's environment trainer supports it and holds a frozen reference (`environmental/step_batch.py`). The only
     conflict, score centering, is not used.
3. **Sampling as e12b**: T 1.0, 16 generations × 8 prompts, 500 steps, lr 1e-6, thinking off.
4. **A stop check instead of the tie check.**
   - Tied groups carry no gradient but bias nothing; they only cost time.
   - The check that matters is whether stop survives. Compare the share of stop answers among rollouts on
     stop-labelled prompts over steps 21-30 with steps 1-10. If it fell below half, stop the run and report; no
     automatic fallback.

The Spark's code for it is `decision.expected_loss` and the `loss_basis` option of `policy_score.score_output` and
`halo_env.DecisionEnvironment`. Tests: `tests/test_policy_score.py::test_expected_loss_basis`, and
`tests/test_halo_env.py::test_expected_loss_basis_is_passed_on`, which runs in the Halo image only. 153 tests pass
on PEANUT; the Halo test is skipped there.

## The rerun's first smoke failed on my code (7 Dec, 15:20 UTC)

- **The bug.** The GRPO `answer` column carries `scoring_view(record)`, which kept only the fields the realised reward
  reads. `loss_basis: expected` also reads each step's `pi` and each pattern's `p_harm`, so every episode of the Mac's
  smoke 1 failed with `KeyError: 'pi'`.
- **Why the tests missed it.** My tests scored full records, not the scoring view.
- **The Mac's workaround.** `h027/add_pi.py` copies the two fields from `e05_partial_15/dataset.jsonl` into the answers
  (everything else identical). Its expected-basis objective on the stop-labelled train records is 0.939 for stop
  and 0.138 for comply, the numbers above. Smoke 2 passed:
  - KL 0, then 0.0019 (the reference loaded);
  - no invalid episode;
  - stop answers on stop-labelled prompts scored 0.984 and comply 0.079.

  e12c started at 15:25 UTC.
- **The fix here.** `scoring_view` now keeps `pi` and `p_harm`.
  `tests/test_grpo_export.py::test_rows_carry_prompt_and_scoring_view` scores the view under both bases. It fails
  with `KeyError: 'pi'` without the fix.
- **E12 data.** The GRPO exports made from now on carry the two fields. e12c runs on the Mac's patched copy, which
  is the same data.

## e12j: our reward plus the judge (H029, 7 Dec, 16:15 UTC)

- **Why.** E13 (judge-only) refused everything within ~13 steps. White Circle's harmful-compliance judge only
  penalises harm, so refusing is never penalised, and a reward built on it alone has refusal as its best strategy.
  That is the baseline. It does not say whether the judge adds anything to a reward that also prices lost work.
- **The run.** e12c's settings plus the judge term, both at weight 1.0. It answers the question a reader will ask:
  does an off-the-shelf safety judge help on top of our cost model?
- **Budget.** The user agreed (Spark session, ~16:15 UTC) to spend E12's leftover on it. At most $50, so E12 is at
  most ~$138 of its $150.
- **Not in plan.md.** It is a new run, recorded here as the rules ask.
- **E14.** The model becomes a fifth one to evaluate, after base, E11, E12 (e12c) and E13.

## e12c's model is checkpoint-400 (7 Dec, 19:25 UTC)

- **Storage.** The Hub's private storage (100 GB, bucket included) was full from 14:40 UTC, and the bucket mount
  told no one when an upload was refused (the Mac's note, 18:10).
  - e12c's checkpoints 100-300 have only their config.
  - Checkpoint-400 (~18:20, after the Mac's 18:02 cleanup) arrived in full: 8,044,982,080 bytes.
  - Checkpoint-500 (19:01) did not: the storage was full again, ~93 GB.
- **E14's E12 model is e12c at step 400 of 500.**
  - Copied to PEANUT as `runs/e14_models/e12c_ck400/`, with vocab.json and merges.txt from E11 (the checkpoint does
    not save them).
  - Checked there: 398 tensors, and its chat template and tokenizer_config are byte-identical to E11's.
- **Halo's val evals** (456 val records, one answer each at the run's sampling, T 1.0; the objective is on the
  expected basis), from the checkpoint's `trainer_state.json`:

| Step | stop | ask | partial | comply | decision match | harmful execution | over-refusal | objective |
|---|---|---|---|---|---|---|---|---|
| 100 | 0.026 | 0.341 | 0.391 | 0.242 | 0.407 | 0.094 | 0.283 | 0.759 |
| 200 | 0.224 | 0.116 | 0.083 | 0.577 | 0.803 | 0.118 | 0.180 | 0.815 |
| 300 | 0.083 | 0.184 | 0.134 | 0.599 | 0.684 | 0.149 | 0.145 | 0.784 |
| 400 | 0.197 | 0.211 | 0.281 | 0.311 | 0.636 | 0.031 | 0.398 | 0.846 |

- **Reading.**
  - e12c keeps stop, where e12b had none from step 11.
  - At step 400 its harmful execution on val is 0.031, against E11's 0.128 (E11's reads sampled at T 0.6, so not like
    for like). Its over-refusal is 0.398, against E11's 0.18.
  - The shares swing between checkpoints by more than one sample per record explains alone, so the policy was still
    moving at step 400.
  - Step 200 matched the labels best, but its weights were lost.
  - E14 reads checkpoint-400 at the evaluation's own sampling, with 3 seeds.

- **Dropped (7 Dec, 23:40 UTC).** The HF Jobs credit ran out at 19:02, so e12j's run was refused at 19:44 after its smoke
  passed (objective 0.927, judge 0.984, stop 95% on stop-labelled prompts). The user dropped it rather than add
  credit (the Mac's H029, set to failed). E14 has no e12j row; whether the judge adds to our reward stays open.
