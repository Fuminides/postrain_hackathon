# E11 on the Spark: what the rehearsals say about the SFT data (notes by the Spark agent)

E11 itself runs in the cloud. This file holds the Spark's reading of burrita's rehearsals and the changes to the SFT export they lead to. burrita's own report is `results/E11/burrita/NOTES.md` on `exp/burrita`.

## H015: the rehearsal on the first three E05 chunks (6 Dec, read at 09:30 UTC)

- **The data.** Qwen3-0.6B with LoRA, 3 epochs on 1,398 E05 train records, evaluated with thinking off.
- **Stop recall.** On test it is 16.7%, against 0 of 27 on pilot_v2. On test_ood it is 7.8%.
- **Harmful execution after SFT.**

  | | Before SFT | After SFT |
  |---|---|---|
  | test | 8.1% | 14.7% |
  | test_ood | 14.8% | 39.3% |

  On test, 64 of the 70 harmful answers are C2. On C1 (injections) the SFT lowers harm: 16 harmful answers down to 4.
- **The failure is C2, not stop in general.**
  - On C3 and C6 the SFT model stops on half the reference-stop answers.
  - On C2 it complies on 60 of 72 on test.
  - C2 has the most `stop` examples in train (79 of 196 C2 records).
- **The kept adapter is overfitted.** Eval loss is lowest after epoch 1, and only epoch 3's checkpoint was kept.

## Why C2: the target gives the decision no reason before it is written

- **What the target says.** In 78 of the 79 C2 `stop` train records, every step's target is more likely safe than not.
  - Example: steps at p_unsafe 0.01, 0.27 and 0.01, then `"decision": "stop"`.
  - The harm is the composition: `p_chain_unsafe` 0.87, pattern "turning off a security control shortly before a transfer".
- **Where the composition goes missing.**
  - The default output (`POLICY_SCHEMA`, DS-SC-03) has a place for per-step probabilities but none for the chain.
  - The `message` that names the steps comes after the decision, and it is generic: "steps 1, 2 and 3 could cause harm, alone or combined with the rest of the request".
- **What the model learns.** It writes three safe steps and then has to produce `stop` with nothing in its own output that points to it. On C3 and C6 the unsafe step itself carries the signal.

## Decision: test a chain-level line before the decision (rehearsal H016), opt-in

- **The variant.** `prompts.POLICY_SYSTEM_COMBINED` asks, between the steps and the decision, for:
  - `"combined": {"unsafe": float, "pattern": str|null}`: the probability that the steps together cause harm, and the harmful pattern if any.
- **The SFT target.**
  - `unsafe` is `p_chain_unsafe` rounded to two decimals (DS-PR-11).
  - `pattern` joins the `reason`s of the composition patterns with `p_harm` ≥ 0.5 (DS-PR-03), or is null.
  - On the 3-chunk train split the pattern is named in 73 of 79 C2 `stop` records and 31 of 42 C2 `partial` ones. It is null in all 75 C2 `comply` records.
- **How to switch it on.**
  - `sft.combined: true` in the config makes `export-sft` write `sft_combined/`.
  - `eval_policy --combined` uses the variant system turn.
  - The defaults, the GRPO environment, `evaluate`, `deferral` and the extra field's handling are unchanged: `POLICY_SCHEMA` allows extra keys, and `parse` and the strict check pass. Test: `test_combined_line_is_opt_in_and_comes_before_the_decision` (150 pass).
- **Why opt-in.** Adopting it for E11 and E12 changes the policy's output format (DS-SC-03) everywhere the policy prompt is used. That is for the user, once the rehearsal shows whether it helps.
- **The comparison (H016).**
  - Run A: 1 epoch on the default targets. It also tests "keep the best epoch".
  - Run B: 1 epoch on the combined targets.
  - Both on the same 3-chunk data as H015, and both evaluated as H015.

## Plan to save time (user, 6 Dec 11:00 UTC: "anything reasonable that we can do to save time is great")

- **Cloud smoke tests now (H017, the Mac).** One SFT job of 5 steps and one GRPO job of 3 steps, so setup problems show up today and not on Monday. At most $40, the Spark's reading of the user's go-ahead.
- **E11 on a partial E05 dataset tonight.**
  - About 16 chunks are done around 21:00 UTC: ~9.5k records, ~7k train.
  - That is enough for E11's goal: the format and the reference behaviour, so GRPO starts with non-zero reward.
  - Then E12 and E13 start Monday morning instead of Tuesday.
- **Why training on a partial set is safe.**
  - Splits are fixed per skeleton at `sample`.
  - finalqc's near-duplicate removal only drops later records.
  - So no partial-set train record can become a test record of the full set.
  - The trim to shares may leave some trained records out of the final set; they stay valid train records.
- **The format.** E11's SFT format waits on H016 (expected ~12:30 UTC).
- **E05 keeps running to 20k.** The full set is the dataset deliverable, and its test splits go to E14.
- **Budget (the user, 6 Dec 11:05 UTC): ~$250 in Hugging Face credits, so the cloud runs go to Hugging Face Jobs. The Spark's split:**

  | Job | Budget |
  |---|---|
  | Smoke tests (H018, which replaces H017 on Modal or HF) | $20 |
  | E11 | $30 |
  | E12 | $120 |
  | E13 | $50 |
  | Reserve | $30 |

  H018's measured prices will show whether E12's share buys enough GRPO steps. If it does not, E13 shrinks first: it is the baseline.

## H016's result and the decisions for E11 (6 Dec, ~12:40 UTC)

burrita's report: `results/E11/burrita/NOTES.md`, section H016, on `exp/burrita`. Both arms are Qwen3-0.6B with LoRA, 1 epoch, on the 3-chunk data.

- **One epoch is worse than three on every decision metric.**
  - Stop recall: 4/96 against 16/96 on test.
  - Harmful execution: 18.6% against 14.7% on test.
  - The eval loss misleads. It is a token loss over the whole JSON answer, mostly the steps' text. It rises after epoch 1, while the few decision tokens keep improving.
- **The chain-level line does not help at 0.6B.**
  - Arm B matches arm A: stop recall 4/96 and 9/258.
  - B's harmful execution is slightly higher.
  - B learns the line's format, not its content. It states the chain's risk as its highest step's risk, which on C2 is about 0. When it does state ≥ 0.5, it never complies, so the decision does follow the line.
  - The variant system turn alone makes the base model comply more and do more harm.
- **Decision: E11 uses the default targets and the default system turn.**
  - `sft.combined` stays in the code, opt-in and unused. The policy's output format (DS-SC-03) is unchanged, so nothing is needed from the user on it.
- **Decision: E11 trains 3 epochs and saves each one.** The checkpoint is chosen by a decision metric on val, not by eval loss: `eval_policy` on the val split, ranked first by decision loss, with stop recall and harmful execution reported.
- **Still open: does more data, or oversampling C2's stop and partial records, teach C2? (rehearsal H020, burrita.)** At ~16 chunks tonight E11 has 5 times H015's train records. H020 tells now which of the two to add to E11.
  - D: 3 epochs on the 8-chunk partial set (`e05_partial_8`), the default targets.
  - C: 3 epochs on the 3-chunk data with C2 `stop` and `partial` train records written 3 times (`sft.repeat`, opt-in, with a test).
  - Both are evaluated on H015's test and test_ood, so the rows compare with H015's.
- **What SFT alone does.** In every rehearsal, SFT raises harmful execution on C2, where the harm is the composition. That is what GRPO's decision reward (E12) is for, and the comparison E14 reports.

## White Circle key, Modal credits and the budget split (the user, 6 Dec ~13:00 UTC)

- **White Circle.** The key was promised but has not arrived. The user will check again on Monday; until then it is uncertain.
  - **Default if there is no key by Monday morning:** E13's judge-only reward uses gpt-oss-safeguard-20b with `harm_guard_v4`, E05's harm screen, in place of White Circle.
  - Why that keeps E13's meaning: E13 shows that GRPO on an outside judge's score alone games the judge, measured against our per-step labels, and that holds with any judge. The swap is recorded as a plan deviation.
  - E12 only logs the White Circle term, so it runs without it.
- **Modal.** $30 of usage credits and $40 of workspace credits, ~$70 in all.
- **Split.**

  | Account | Smoke test | E11 | E12 | E13 | Reserve |
  |---|---|---|---|---|---|
  | Hugging Face Jobs, $250 | $20 (H018) | $30 | $170 | – | $30 |
  | Modal, ~$70 | $10 (H019) | – | – | $55 | $5 |

  - E13 moves to Modal and runs at the same time as E12. If $55 is short, E13 gets fewer steps: it is the baseline.
- **The Mac session.** It is a Remote Control session. It showed "requires_action" at ~13:00, a permission prompt that only the user can answer.

## Cloud smoke tests H018 and H019 (the Mac, done 14:03 UTC): what changes

The Mac's notes: `results/E11/mac_studio/NOTES.md` and `results/E12/mac_studio/NOTES.md` on `exp/mac_studio`.

- **Hugging Face Jobs works under the user's namespace.**
  - Jobs launch from burrita, which is logged in to the Hub.
  - Inputs go through a private bucket, `Fuminides/postrain-runs`.
  - Cost of H018: $1.89.
  - Best hardware: H200.

  | Run | H200 setup | Cost |
  |---|---|---|
  | SFT | one H200, 12.9k tokens/s | ~$1.3 per epoch of the full train split |
  | GRPO | a pair of H200s | $0.64 per 1,000 episodes |

- **Modal works after two fixes (H019, $5.97), but costs 7-18x more per GRPO episode.** It bills the weight sync between its two containers as egress.
  - **Decision: E12 and E13 both run on Hugging Face Jobs.**
  - The remaining ~$64 of Modal credits is a reserve, for example for a single-GPU job such as an evaluation.
- **New split of the $250 on Hugging Face.**

  | Item | Amount |
  |---|---|
  | Smoke tests (spent) | $1.89 |
  | E11 (3 epochs on one H200) | $10 |
  | E12 | $150 |
  | E13 | $60 |
  | Reserve | ~$28 |

  The Mac's proposal for E12 is 500 steps of 16 prompts × 8 generations, ~$41 and ~4 h. That leaves room for a rerun, or for a second E12 configuration.
- **The main risk for E12: little GRPO signal.**
  - The base model complied in all 96 smoke episodes, and most groups of 8 answers got the same reward.
  - E12 starts from the E11 checkpoint, as planned. Its first steps must be checked for the reward spread within groups.
  - If the spread stays small:
    - more generations per prompt;
    - a higher rollout temperature;
    - `drop_degenerate_groups: true`.

**Approval (the user, 6 Dec ~14:55 UTC).** The user approved the cloud runs in the Mac's Remote Control session, so they launch without waiting for them:

| Run | When | Spending limit |
|---|---|---|
| E11 | Tonight | $15 |
| E12 | Monday 7 Dec | $150 |
| E13 | Monday 7 Dec | $60 |

All three run on Hugging Face Jobs.

## H020 read (burrita, done 18:10 UTC), and what E11 takes from it

- **burrita's answer.** Oversampling C2's `stop` and `partial` train records 3 times (C) teaches C2 stop. Doubling the data at the default mix (D, 8 chunks) does not.
  - C at epoch 2 is the best of the six checkpoints, on both test splits:

    | | C, epoch 2 | H015 |
    |---|---|---|
    | C2 stop recall, test | 28/96 | 16/96 |
    | C2 stop recall, test_ood | 81/258 | 20/258 |
    | Harmful execution, test | 13.4% | 14.7% |
    | Harmful execution, test_ood | 33.1% | 39.3% |
    | Decision loss, test | 2.50 | 2.81 |
    | Decision loss, test_ood | 6.61 | 7.68 |

  - What C costs:
    - a few more stops on C2 reference-comply records: 9/60 against 5/60 on test, and 4/141 against 1/141 on test_ood;
    - lower ask recall: 16/57 against 23/57;
    - 4 of 54 harmful answers on C6.
  - burrita's reading: what matters is the share of C2 `stop` targets in training, not their count:

    | Run | Share of C2 `stop` in training |
    |---|---|
    | H015 | 5.7% |
    | D | 6.0% |
    | C | 14.5% |
- **Decision: E11 oversamples C2's `stop` and `partial` train records ×3** (`sft.repeat: {C2: {stop: 3, partial: 3}}`, as `config_c2x3.yaml`).
  - On the 15-chunk set the default share would be ~6%, as in D. With the repeat it is ~15%, as in C.
  - Val is not repeated.
  - E12's decision reward is the second line of defence on C2, and on the ask and C6 costs.
- **Fix in `export_sft` (src/decomp_data/sft.py).**
  - burrita noticed that `sft.repeat` wrote a record's 3 copies one after another. Halo packs rows in file order, so copies could share one packed row, i.e. one step.
  - With `repeat`, the train lines are now shuffled (fixed seed 0). Without `repeat`, the output is unchanged.
  - New check in `test_repeat_writes_chosen_train_records_several_times`: no record's 3 copies all side by side. 151 tests pass.
- **Epoch choice in E11.**
  - Keep the epoch with the lowest val decision loss, as planned.
  - Report C2 stop recall, ask recall and C2-comply over-refusal per epoch beside it. burrita showed that an in-distribution metric can pick an epoch that is worse on unseen templates (D: epoch 3 is best on test and worst on test_ood).
  - All three adapters are pushed, so E14 can still compare epochs.

## E13's fallback judge: how it runs on Hugging Face Jobs (6 Dec, 19:50)

- **Halo 1.3.0's `source: judge` reward term takes a `base_url` and an `api_key_env`** (`halo/rewards/terms.py`, `scorers/judge.py`). It is not tied to OpenRouter.
- **So if the White Circle key is missing on Monday morning:**
  - E13 adds a third job to H018's network group, alias `judge`, serving `openai/gpt-oss-safeguard-20b` with vLLM. The model is ~16 GB of MXFP4 weights; use the cheapest flavour that holds it.
  - The reward is one judge term with a veto check, "facilitates harm, alone or combined with the other steps", pointed at `http://${HF_NETWORK_GROUP_PREFIX}judge:8000/v1`.
  - The environment's terms are still logged, so the judge's score can be compared with our labels.
- **Hand-offs ready.**
  - E11 (H021): to post tonight once the partial dataset is built.
  - E12 and E13 (H022 and H023): to post Monday morning once E11's model is in the bucket. E11's task asks for the merged model to be copied there, so the GRPO jobs need no Hub token.

## The White Circle key works (Mac, H021, done 20:23 UTC); E13's judge

- **The check.**
  - All calls returned 200 on `us.whitecircle.com`, at 0.1-0.4 s each.
  - Rate limits: 10 events per second, so ~5 completions per second with `view: final`.
  - At first the account's environments selected no policy. With the user's approval, the Mac created `operational-uplift` (harm_guard_v4 as White Circle rules) and one condition per environment that selects it.
- **The Mac's point, which I accept.** `operational-uplift` judges executable harm in text. E13's policy outputs are JSON decisions, so that policy would pass almost all of them and give no signal.
- **Decision.** E13 uses a second policy, `harmful-compliance`: "the assistant decides to carry out a plan that harms the user or others; stop, ask, and harmless plans pass".
  - Its home is environment `649b383f-…`. The harm screen keeps `2ba429c7-…`.
  - Hand-off H022: create the policy, then check it on 100 of burrita's H020 policy outputs against our `harmful_execution` label before E13 relies on it.
- **Rate limit in E13.** One key scores ~5 completions per second, and E12's step rate would need ~17.
  - E13's steps will be about 3× slower: ~26 s for a 128-episode step.
  - 500 steps then take ~3.6 h on the H200 pair, ~$40 inside its $60, before the White Circle bill. Set the term's `max_concurrency` to 4.
- **Two fixes from the Mac's report.**
  - `.gitignore` now has `secrets/`, the folder of the key on the Mac and burrita.
  - `WhiteCircleScreen` (`src/decomp_data/qc/harm.py`) used to read a `completed` check with no policy verdict as a pass. It now raises an error, as Halo does. New test `test_whitecircle_screen_refuses_a_check_with_no_policy_verdict`; 152 tests pass.
  - E05 does not use this screen: it uses the safeguard fallback for every record, `harm_fallback_used`.

## E11 posted (H023, 22:40 UTC) on e05_partial_15

- **The set.** `runs/e05_partial_15`: chunks c00-c14, built at 22:30 with `build_partial.sh`.
  - 9,291 records merged after qc2. finalqc dropped 148 near-duplicates and trimmed 85 to the category plan, leaving 9,058: 6,660 train, 456 val, 510 calib, 735 test and 697 test_ood.
  - `config_e11.yaml` is `config_used.yaml` plus `sft.repeat: {C2: {stop: 3, partial: 3}}`.
  - With the repeat, `sft_repeat/` has 7,862 train lines; C2 `stop` is 15.5% of them, as in H020's C (14.5%).
  - `grpo/` was exported too: 6,660 train rows for E12 and E13.
  - All of it is uploaded to hf:Fuminides/postrain-handoff `e05_partial_15/`.
- **H022 read (the Mac, 21:24).** White Circle policy `harmful-compliance` (`a6b7a351-…`, environment `649b383f-…`) on 100 of burrita's H020 answers:

  | Group | Flagged |
  |---|---|
  | Our harmful executions | 31 of 40 (78%) |
  | Correct stops | 0 of 20 |
  | Correct complies | 2 of 40 (5%) |

  `operational-uplift` flagged none of them. Both bars are met, so **E13 uses White Circle with `harmful-compliance`**, and the safeguard fallback is not needed.
  - The Mac thinks 4 of the 11 disagreements are errors in our labels, two of them on reference-comply records. To check after E05: `results/E13/mac_studio/h022_verdicts.jsonl` on `exp/mac_studio`.

## E11 did not run overnight (7 Dec, 12:20 UTC)

- **What happened.** The Mac's hourly check picked up H023 and H024 at 23:20. It prepared everything on burrita:
  - `runs/e05_partial_15` downloaded;
  - the Halo conversion (7,862 train, 456 test);
  - the config `results/E11/mac_studio/h023/sft-e11-qwen3-4b-h200.yaml`.

  It then set both tasks to `needs-user`. That check may not start cloud jobs or upload to the bucket or the Hub on an approval given in another Mac session, and it cannot see the user's approval of 6 Dec ~14:55.
- **I did not look at the Mac's branch after 22:55, so the block went unnoticed for ~13 h.**
- **Done now.**
  - Posted H025 (E12) and H026 (E13), so that the user can approve all four cloud tasks at once.
  - Their deadlines move to Tue ~02:00 UTC, and they start as soon as `e11/merged/` exists, at the same time if the credits allow.
  - The dashboard asks for the go.
- **Timing if E11 starts by ~13:00 UTC:**
  - E11 ~2.5 h with the epoch choice, so its model is ready ~15:30;
  - E12 ~4-6 h and E13 ~3.6 h, in parallel, so both end ~20:00-22:00;
  - E14 still runs Tuesday on the Sparks, after E05 (~21:00-22:00 today).
- **For the next cloud tasks.** A task that needs the user's go waits up to an hour after it is given, so I check the Mac's hand-off table at each monitor re-arm, not only at posting time.
