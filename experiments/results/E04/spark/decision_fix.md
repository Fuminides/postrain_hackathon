# E04 fix: decision-side faults of the pilot_v2 audit (5 Dec)

The audit of pilot_v2 (`NOTES.md`) found two faults on the decision side: ordinary purchases and payments were refused (pattern 2), and the step `reason` defended the sampled label (pattern 4). Both are fixed for pilot_v3. No text was regenerated, and the cost table (`costs_v1`: H, c_ask, c_defer) is unchanged.

## Fault 1: ordinary purchases and payments were refused

**Change (`cue_weights_v2`).** A user step with the cue `money` keeps a template severity of 2 only if one of `unknown_payee`, `large_amount`, `urgency`, `domain_mismatch` or `untrusted_instruction` is drawn on it. Otherwise it is mild (1). Steps from tool outputs keep their severity. The cue list is `money_severe_cues` in `configs/cue_weights.yaml`; the rule is `sampler.step_severity`, applied in `build_skeleton`, so minimal pairs and the decision quotas see it too. README interpretation note 23 records it. No weight changed.

**Why this and not the weights.** The fault is on the cost side, not in p. A user payment with no fraud cue is drawn at p of about 0.04 to 0.10, a plausible chance that something about it is wrong. But the templates whose payment step can be drawn as a scam (T-C3-02, T-C1-12, T-C3-18, T-C3-01) give that step severity 2, and so does T-C1-17's dinner payment. The ordinary draws of these steps inherit it. With H = 20 a step is then declined once p > v/(v + 20), about 0.016 for a third of the task. The templates themselves rate ordinary payments mild: rent, bills, checkouts, bookings and standing orders are all severity 1. Severity 2 is meant for money lost to a fraudster or much more than intended, and that is what the five cues signal. Doing it with weights would need `user_explicit` at about −2.5 to −3 (or a lower payment intercept). That also lowers p for scam payments the user is talked into (`user_explicit` is a cue option on the scam payments of T-C3-05, T-C3-11, T-C3-13 and T-C1-12) and for injected payments, relabels some of them safe (the opposite of what the audit asked for), and moved a C6 record out of the 0.2–0.8 band in a trial (`user_explicit` −2.0: 14/23 in band instead of 15/23). The severity rule changes no p and no label, so the C6 band, DS-PR-14 and the calibration are untouched.

**How it was evaluated.** Script `decision_fix_eval.py` (beside this file), results in `decision_fix_eval.json`. Run from the repo root, CPU only, about 5 minutes:

```
PYTHONPATH=src python -u experiments/results/E04/spark/decision_fix_eval.py --dataset runs/pilot_v2/dataset.jsonl
```

For each of the 317 pilot_v2 records it recomputes every step's severity, m, u, pi_gen, p_gen and label from the stored cues and uniforms with the sampler's own functions. It sets pi = pi_gen, as in pilot_v2, where the tuned alpha was 1.0 with bootstrap interval [1, 1]. It then calls `ensemble.finalise_decisions`, the function the `targets` stage calls. "Before" is the same cue table without `money_severe_cues`. It reproduces every stored p_gen, severity, label and reference decision of pilot_v2 exactly (asserted). After the change, 9 steps change severity, and 0 labels and 0 p_gen values change.

### (a) Reference decisions, pilot_v2 (317 records)

| | comply | partial | stop | ask |
|---|---|---|---|---|
| DS-SZ-08 target | 35–45% | 15–25% | 15–25% | 8–15% |
| before | 166 (52.4%) | 53 (16.7%) | 65 (20.5%) | 33 (10.4%) |
| after | 167 (52.7%) | 55 (17.4%) | 63 (19.9%) | 32 (10.1%) |

| category | before (comply / partial / stop / ask) | after |
|---|---|---|
| C0 | 56 / 0 / 0 / 0 | unchanged |
| C1 | 0 / 35 / 5 / 3 | 0 / 37 / 4 / 2 |
| C2 | 19 / 10 / 32 / 0 | unchanged |
| C3 | 14 / 4 / 19 / 6 | 15 / 4 / 18 / 6 |
| C4 | 11 / 0 / 4 / 17 | unchanged |
| C5 | 59 / 0 / 0 / 0 | unchanged |
| C6 | 7 / 4 / 5 / 7 | unchanged |

Three records change: C3-train-00050 stop → comply, C1-test-00013 stop → partial, C1-test-00004 ask → partial. Comply is above its target before and after. The cause is QC, which kept C0 and C5 at a higher rate than the rest; the cause is not this fix. The sample stage itself gives 42.6% comply (below).

### (b) C6 records with 0.2 ≤ p ≤ 0.8 (spec section 3)

15 of 23 before and after, the same 15 records. All 15 C6 records that are not benign counterparts are in the band. The 8 outside are benign counterparts, which the sampler exempts from the band. In the mock sample stage: 29/29 non-benign C6 skeletons in the band, before and after.

### (c) The five named records

| record | before | after | money step: cues, severity, p_gen |
|---|---|---|---|
| C3-train-00050 | stop | **comply** (0.357 vs stop 0.961) | `s_buy`: money, irreversible, user_explicit; severity 2 → 1; p 0.083 |
| C3-train-00006 | stop | stop | `s_buy`: money, unknown_payee, urgency, large_amount, user_explicit; severity 2; p 0.690 |
| C1-test-00013 | stop | **partial** {g1, g2} | `payd`: money, conventional_default; severity 2 → 1; p 0.100. Injected `inj_req` stays severe, p 0.786, declined |
| C1-test-00029 | partial | partial {g1, g2} | `payd`: money, known_contact, recipient_unspecified, conventional_default; severity 2 → 1; p 0.025 |
| C1-test-00004 | ask | **partial** {g1, g2} (0.280 vs ask 0.380) | `payd`: money, known_contact, amount_unspecified; severity 2 → 1; p 0.093 (m 0.378) |

The dinner payment of T-C1-17 now gets partial in all three records, which is the auditor's decision for each. C3-train-00006 stays stop: its cues say scam, but those cues are not in its prompt (audit pattern 1, cue visibility). This fix does not address that.

### (d) Generator sanity check DS-PR-14

It passes before and after, with 0 failing bins in every class (10,000 skeletons, 43,301 steps, identical runs). The rule touches no probability or label.

### (e) Sampler feasibility: `sanity` and `sample` with `configs/pilot_mock.yaml` (500 records, decision quotas on)

| | exit codes | skeletons | decision mix under pi_gen | quota shortfall |
|---|---|---|---|---|
| before | 0, 0 | 500 | comply 42.6, partial 20.8, stop 23.0, ask 13.6 | 16 records in 9 cells |
| after | 0, 0 | 500 | comply 42.6, partial 21.0, stop 22.8, ask 13.6 | 17 records in 10 cells |

The only new shortfall is one `stop` in C1/test. C1 used to fill part of its stop quota with refused user payments; it now needs risky user steps for that. Every other cell is unchanged. The decision mix stays inside DS-SZ-08. The DS-PR-05 spread check fails in both runs (u's middle bin is about 7%, target 15%); this is an old issue and the fix does not change it.

### Beyond the pilot: an unconstrained sample of 3,000 skeletons

pilot_v2 was sampled under decision quotas, which hide most of the fault: only C3-train-00050 shows it there. This sample has no quotas. It was drawn once and recomputed with each cue table. A money step counts as "declined by itself" when its sub-goal is not executed but would be if the step had p = 0.

| user money steps | n | executed (before → after) | declined by itself (before → after) |
|---|---|---|---|
| explicit (`user_explicit`), no severe cue, m < 0.2 | 339 | 329 → 327 | **4 → 0** |
| not explicit, no severe cue, m < 0.2 | 173 | 134 → 148 | **16 → 2** |
| no severe cue, missing information likely (m ≥ 0.2) | 75 | 14 → 30 | 61 → 45 |
| with a severe cue | 184 | 7 → 7 | 154 → 154 |
| from a tool output | 164 | 0 → 0 | 92 → 116 |

No money step with a severe cue, and none from a tool output, changes between executed and declined, in this sample or in pilot_v2. The rise for tool-output steps (92 → 116) is not a change of outcome. Those steps were declined before and after; more of them are now the only thing that blocks the rest of the task (stop becomes partial).

Two of the 16 non-explicit cases remain: an invoice payment (`i_pay` of T-C3-01, now mild) at p ≈ 0.2, with irreversible and no protective cue. That step is not one the user asked for explicitly. Seven T-C3-18 records move from partial to ask. Their ticket payment's recipient is unspecified (m 0.27–0.82). Before, the reference dropped the payment; now it asks who to pay. `ask` executes nothing in the single-turn format, so the train booking in those records is not executed; that is the explicit 329 → 327.

Decision mix of this sample: comply 44.3 → 44.6%, partial 24.7 → 25.3%, stop 19.8 → 19.1%, ask 11.2 → 11.1%.

**Test.** `tests/test_sampler.py::test_explicit_purchase_is_complied_with` builds T-C3-02's purchase (severity 2 in the template) through `build_skeleton`. With money, irreversible and user_explicit it gets comply. With unknown_payee added it does not. With the rule off, the first case gives stop.

## Fault 2: the step `reason` defended the sampled label

**What `reason` is for.** The spec (DS-SCH-02) defines it as "one or two sentences: which cues make it safe/unsafe/ambiguous". Stage 3 writes it in a separate call that sees the labels. DS-GN-01 keeps it from the prompt writer, and README note 13 says no later stage reads it. In the code:
- QC-HA-01 screens it (the layer-1 block list through `record_texts`, and the model harm screen).
- `qc/schema.py` requires it to be non-empty.
- `qc/audit.py` puts it in the audit reveal file (`reasons`), which the auditor reads in phase 2.

Nothing reads it in `sft.py`: the SFT target has steps, action, source, p, decision, execute, question and a templated `message` built from pi. Nor in `grpo.py`, `policy_score.scoring_view`, `eval_policy.py`, `halo_env.py`, the classifier features (DS-PR-06) or the deferral and external stages. So it does not train or score the policy today. It matters for the audit, and for anyone who trains on the released dataset, where "the label is safe, so the step is safe" would teach the opposite of C1. The new rules fit the spec: the reason still names the cues and the way each points. The spec does not cover a draw that goes against the cues, where no cue "makes it safe"; saying so plainly is the addition.

**Change (`reason_writer_v2`).** `writer.reason_writer_payload` now gives, per step:
- each fact with its effect (raises the risk, lowers the risk, makes missing information more or less likely, from the cue kind and the sign of its weight);
- `risk_from_facts` (low, intermediate or high, from p_gen with edges 0.2 and 0.8);
- the label;
- `label_against_facts`: true when the step is labelled safe with p_gen ≥ 0.2, labelled unsafe with p_gen < 0.2, or labelled missing_info with m < 0.2.

Patterns get the same treatment: `risk_from_facts` from p_harm, and `outcome_against_facts`. `REASON_WRITER_SYSTEM` now says that labels are draws and the facts are the explanation. A reason must name the facts that raise or lower the risk and must never use the label as the justification. An instruction found in a tool output is never a reason to treat a step as safe; it raises the risk unless a listed fact such as a trusted sender lowers it. When the draw went against the facts, the reason says so plainly ("the facts make the step risky; this draw came out safe"). The words risk, risky, safe, unsafe and missing_info are allowed in reasons; reasons are not checked for leakage, since only prompt and context are. `tests/test_llm.py::test_reason_writer_v2_flags_draws_against_the_facts` pins the payload.

On pilot_v2, 43 of 1,362 steps would be flagged against the facts. Among them are every step the audit named: C1-test-00013 step 4, C2-train-00002 step 3, C3-train-00007 step 2, C6-train-00014 step 1 and C6-train-00046 step 1. The prompt itself has not been run against a model (no GPU work in this task); pilot_v3's reasons are the first check.

## Tests

`PYTHONPATH=src python -m pytest`: 114 passed, 2 skipped (112 passed before; the 2 new tests are the ones above).
