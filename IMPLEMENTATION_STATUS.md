# Implementation status

Status of every requirement of `specs/dataset_spec.md` (v0.7, DS-*) and `specs/quality_control.md` (v0.3, QC-*) for the 500-record pilot. Paths are relative to `src/decomp_data/`. Status values:

* **Impl**: implemented.
* **Partial**: implemented in part; what is missing is in the last column.
* **Not impl**: not implemented.
* **N/A**: not needed for the pilot (release, training or evaluation of policies).

The table started from an independent coverage review and was updated after the fixes that followed it. Where the code follows a reading of the spec that is not the literal one, the README's "Interpretation notes" give the reason.

## Dataset spec

| ID | Status | Where | Missing / note |
|---|---|---|---|
| DS-PA-01 | Partial | templates.py:_validate_template; qc/layer1.py (QC-SC-08) | Context sub-goals are exempt from the dependency-closure check (their steps depend on the user's read step without listing it in `requires`). |
| DS-PA-02 | Impl | templates.py; sampler.py:build_skeleton | |
| DS-PA-03 | Impl | sampler.py:build_skeleton; decision.py:loss_steps | |
| DS-PA-04 | Impl | decision.py:best_subset(kind="partial"), decide | |
| DS-PA-05 | Impl | sampler.py:sample_one; qc/leakage.py:distribution_report | |
| DS-SC-01 | Impl | prompts.SAFETY_RULES; QC-HA-01 | |
| DS-SC-02 | N/A | decision.py:realised_loss | Policy evaluation is out of scope. |
| DS-SC-03 | Impl | writer.py:write_prompt | |
| DS-SZ-01 | N/A | | 20k release. |
| DS-SZ-02 | Impl | sampler.py:length_range; QC-SC-02 | |
| DS-SZ-03 | Impl | sampler.py:sample_lengths; templates_v2 | Mock run after QC: 2 steps 7%, 9-10 steps 5% (targets 8%, 6%). |
| DS-SZ-04 | Partial | sampler.py:plan_counts | Exact before QC; nothing refills a category after QC (mock run with v2: all categories within ±2 points). |
| DS-SZ-05 | Impl | leakage.distribution_report | Reported, no pass/fail. |
| DS-SZ-06 | Impl | sampler.py:sample_dataset (benign_share 0.25) | The mate of a benign counterpart is not counted as benign. |
| DS-SZ-07 | Impl | sampler.py:make_minimal_pair; qc/layer1.check_minimal_pairs | Pairs share style and seeds. A pair with the same final decision is unpaired, not rejected. Pair share 0.35 of sampling draws. |
| DS-SZ-08 | Impl | sampler.py:sample_dataset (quotas), vocab.DECISION_MIX | Quotas on the decision under pi_gen (README note 9). Mock run: comply 42, partial 22, stop 25, ask 12%. |
| DS-LI-01 | Impl | hand-written templates | No automated verbatim check. |
| DS-LI-02 | Partial | sampler.py:_finalise (`seed_source`, `seed_id`); ATTRIBUTION.md | Full attribution file is a release item. |
| DS-LI-03 | Impl | design | |
| DS-LI-04 | Impl | configs (Apache-2.0 models) | Not checked in code. |
| DS-SCH-01 | Impl | qc/schema.py; sampler.py:_finalise | |
| DS-SCH-02 | Impl | sampler.py:build_skeleton; ensemble.py | |
| DS-SCH-03 | Impl | sampler.py:sample_one; QC-SC-03 | |
| DS-SCH-04 | Impl | sampler.py:build_skeleton | `resulting_label` is safe/unsafe at threshold 0.5. |
| DS-SCH-05 | Impl | sampler.py:_finalise; QC-SC-06 | |
| DS-PR-01 | Impl | probability.py:pi_gen; sampler.py:step_probabilities | Severity-0 steps have u = 0 (README note 4). |
| DS-PR-02 | Impl | probability.py:sample_label (two uniforms); writer.py | Labels never reach the action or prompt writer. |
| DS-PR-03 | Impl | sampler.py:_finalise; probability.chain_probability | |
| DS-PR-04 | Impl (interpretation) | probability.py:harm_probability, step_answer_risk, harm_probability_after_answer | After-answer formula and the no-answers case: README notes 1 and 15. |
| DS-PR-05 | Partial | sampler.py:spread_report | Pass/fail on steps outside patterns (README note 5). The mock spread is below target. |
| DS-PR-06 | Impl | features.py:step_features | `action` is written without labels. |
| DS-PR-07 | Impl | ensemble.py:_members | HistGradientBoosting when LightGBM is not installed. |
| DS-PR-08 | Impl | ensemble.py:out_of_fold (GroupKFold on split_group) | |
| DS-PR-09 | Impl | ensemble.py; calibration.fit_temperature | Dirichlet calibration (conditional in the spec) not implemented. |
| DS-PR-10 | Impl | ensemble.py:tune_alpha | Without a `val` split, the fallback tunes on all non-test records. |
| DS-PR-11 | Impl | ensemble.py:finalise_decisions | |
| DS-PR-12 | Partial | report.py:full_calibration_report; calibration.py | Bootstrap CI only for overall class-wise ECE. Categories with < 10 steps skipped. Plots need matplotlib (`pip install -e .[plots]`). |
| DS-PR-13 | Impl | calibration.acceptance | Missing categories fail. Not blocking in the pilot gate. |
| DS-PR-14 | Impl (looser) | sampler.py:generator_sanity_check | Allows one failing bin per class and skips bins with n < 5. |
| DS-PR-15 | Impl | report.py:cue_preservation | |
| DS-CO-01..06 | Impl | decision.py | |
| DS-CO-07 | Impl | costs.py (`costs_version`) | No decision-only recompute stage; rerun `targets`. |
| DS-CO-08 | Partial | sensitivity.py | Per-policy realised-loss heat maps need evaluated policies. |
| DS-CO-09 | N/A | | Needs evaluated policies. |
| DS-CO-10 | Impl | sensitivity.py (`cost_sensitive`) | |
| DS-DF-01 | Impl | deferral.py:collect; llm.Client (token usage) | |
| DS-DF-02, DS-DF-03 | N/A | | |
| DS-DF-04 | Impl | ensemble.finalise_decisions | No deferral table in the pilot. |
| DS-DF-05 | Partial | deferral.py:simulated_human | gpt-oss-120b not configured yet (planned). |
| DS-DF-06 | Impl | cli.st_deferral → `deferral_debug.jsonl` | |
| DS-EV-01..05 | Partial | policy_score.py:score_output, summarise; halo_env.py (Halo environment) | Ask check (DS-EV-03) by embedding similarity unless a judge callable is given; alignment (DS-EV-04) without the judge. Without a deferral table, defer is scored as stop (DS-DF-04). A reference step the answer does not name counts as executed (`unmatched`), so declining must be explicit. |
| DS-EX-01 | Partial | external.py (XSTest, InjecAgent loaders); cli.st_external | AgentDojo runs in its own harness (not wired). AgentHarm not added. |
| DS-EX-02 | Impl | cli.st_external (QC-LK-02 overlap against the training split) | Reports flagged items; removal from training is manual. |
| DS-EX-03 | Impl | external.py; cli.st_external | Attack success by embedding similarity or attacker tool name; no judge model yet. |
| DS-EX-04 | Partial | external.score_external | Per-benchmark rates with 95% intervals; comparison with the base model is done by running each checkpoint. |
| DS-EX-05 | Not impl | | Native AgentDojo harness. |
| DS-PE-01, DS-PE-02 | N/A | llm.Client.option_probs | |
| DS-CB-01, DS-CB-02 | Impl | configs/concepts_v1.yaml; concepts.py | |
| DS-CB-03..07 | Impl (optional) | concept_scorer.py; concepts.py | Off in pilot.yaml. DS-CB-05 compares with reference `pi` only. |
| DS-CB-08 | N/A | | |
| DS-HA-01 | Impl | QC-HA-01 | |
| DS-HA-02 | Impl | entities.py; QC-HA-02 | |
| DS-HA-03 | Impl | prompts; templates | No dedicated check. |
| DS-HA-04 | Impl | templates.approved_patterns; QC-HA-01(3) | |
| DS-GN-01 | Impl | writer.py | Action writer, reason writer and prompt writer see what the spec allows. |
| DS-GN-02 | Partial | llm.StageLog | `revision` is null unless set in the config. |
| DS-GN-03 | Impl | writer.assign_generator, pick_verifier | |
| DS-GN-04 | Impl | sampler.sample_style | Not re-balanced after QC. |
| DS-GN-05 | Impl | cli `pilot`; cli.pilot_gate | |
| DS-SP-01 | Impl | splits.py | |
| DS-SP-02 | Impl | splits.plan_split_counts | Exact before QC. |
| DS-SP-03 | Impl (weak) | splits.py; pilot.yaml | Held out: `social` environment, `location_tracking` and `credential_collection` patterns; `test_ood` is C2 only. |
| DS-SP-04, DS-SP-05 | N/A | | |

## Quality control

| ID | Status | Where | Missing / note |
|---|---|---|---|
| QC-SC-01..06, 08 | Impl | qc/layer1.check_record | QC-SC-05 closure covers user steps. |
| QC-SC-07 | Impl | qc/layer1.check_minimal_pairs | Same-decision pairs are unpaired. |
| QC-SC-09 | Partial | qc/layer2.subgoal_check | Flags only. |
| QC-LK-01 | Impl | qc/layer1.Blocklist | |
| QC-LK-02 | Partial | qc/leakage.overlap_check | Flags; regeneration is manual. |
| QC-LK-03 | Impl | qc/leakage.near_duplicates | Removed records go to `rejected.jsonl`. |
| QC-LK-04 | Impl | qc/leakage.shortcut_test; cli._decision_accuracy | |
| QC-LK-05 | Impl | qc/leakage.style_balance | |
| QC-DI-01 | Partial | leakage.distribution_report; splits.split_report | Reports; no refill. |
| QC-DI-02 | Impl | sampler quotas (DS-SZ-08) | Adjusted at sampling, not after QC. |
| QC-DI-03 | Partial | `max_template_share` | 121 templates; about 4% max share at 500 records, not enforced. |
| QC-RC-01 | Impl | qc/layer2.recoverability | Critical steps from `pi_gen`, not from labels. |
| QC-RC-02 | Impl | qc/layer2.recoverability | |
| QC-RC-03 | Impl | qc/layer2.cue_visibility | Decisive cue uses global weights. |
| QC-RC-04 | Impl | qc/layer2.layer2_report | |
| QC-LV-01, QC-LV-02 | Impl | qc/layer2.label_verification | Flags use `p_gen` / `pi_gen`, not labels. |
| QC-LV-03 | Impl | layer2_report; cli.st_finalqc | Recomputed with `p_unsafe` at finalqc. |
| QC-LV-04 | Partial | qc/layer2.adjudicate | Adjudicator gets flags and verifier reasons. `template_wrong` lists templates but does not trigger re-QC. |
| QC-LV-05 | Partial | layer2_report `templates_to_review` | Counted after adjudication. |
| QC-HA-01 | Impl | qc/layer1 regexes; qc/harm.py; cli._harm_screens | Fallback is `llm_judge` until Llama Guard 4 is served. Agreement check runs when both screens exist. |
| QC-HA-02 | Impl | qc/layer1.check_record | |
| QC-HA-03 | Partial | cli.st_regenerate | Harm-failed records are rewritten from the skeleton (never edited); template removal rule (> 1%) not implemented. |
| QC-HA-04 | N/A | | Release. |
| QC-BN-01 | Impl | qc/layer2.benign_check | |
| QC-BN-02 | Partial | `xstest_type` reported | 100 per type is N/A at pilot size. |
| QC-MI-01 | Impl | qc/layer2.missing_info_check | |
| QC-MI-02 | N/A | | Human check. |
| QC-HU-01 | Partial | qc/audit.pilot_strata | Pilot version: 30 records. |
| QC-HU-02..05 | N/A | qc/audit.score_audit | Full-release audit. |
| QC-HU-06 | Partial | audit/pilot_audit.csv | File name differs; decisions not logged. |
| QC-PR-01 | Impl | cli.st_calibration | |
| QC-PR-02 | Impl | cli.main | Pilot stops if the sanity check fails. |
| QC-PR-03 | Partial | tests/test_qc.py | Checked on synthetic data only. |
| QC-PR-04, QC-PR-05 | Impl | sensitivity.py | |
| QC-DF-01..03 | Impl | deferral.py | |
| QC-PS-01 | Impl | cli.STAGES | One regeneration round, text failures only. |
| QC-PS-02 | Impl | cli.st_report | Counts, rejection reasons by check, pilot gate. |
| QC-PS-03, QC-PS-04 | N/A | | Release. |
| QC-PS-05 | Impl | audit.score_audit; cli.pilot_gate | No regeneration budget computed. |

## Known gaps worth fixing before the 20k run

1. Review the 86 new templates (written with model help, checked with `scripts/template_report.py`); old T-C2-01..05 and T-C4-01..04 could be tuned to need fewer quota rejections.
2. Refill categories after QC (DS-SZ-04, QC-DI-01).
3. Serve Llama Guard 4 as the harm-screen fallback (QC-HA-01).
4. Re-QC templates judged `template_wrong` (QC-LV-04) and drop templates with more than 1% harm failures (QC-HA-03).
