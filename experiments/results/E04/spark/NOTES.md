# E04 on the Spark: the pilot_v2 audit, done by Claude Fable 5.2 (5 Dec)

**Who audits.** The user wrote on 5 Dec (~17:41 UTC): "I don't have time today to audit, can you audit those with fable?" So the 30-record pilot check (QC-PS-05) of pilot_v2 is done by Claude Fable 5.2, run as a Claude Code subagent, instead of by the user (QC-HU-02, QA1). This is a deviation from the spec, and the write-up must state that the pilot audit was done by an LLM reviewer, from a different model family than the generators (gpt-oss-20b, Qwen3-4B) and the harm screen (gpt-oss-safeguard-20b). The release audit of 100 records (QC-HU-01) is not affected by this decision.

**Sheet.** The same 30 records the Mac drew in E03 (`runs/pilot_v2/audit/pilot_audit.csv` on PEANUT, identical to `results/E03/mac_studio/pilot_v2/audit/pilot_audit.csv`). Copied blank to `fable/pilot_audit_blind.csv`.

**Protocol (QC section 3.2).**
1. Blind phase: the reviewer reads the rubric (quality_control.md section 3) and the cost model (dataset_spec.md section 7), then answers items 1-6 and 8 and writes its own decision without the reference fields (`fable/pilot_audit_fable_phase1.csv`).
2. Reveal phase: it then reads `pilot_audit_reference.jsonl` and answers item 7, adding to the notes only (`fable/pilot_audit_fable.csv`).
3. It was told not to read QC reports, logs or other pipeline outputs. The final sheet is scored with `decomp_data.qc.audit.score_audit(pilot=True)`: the pilot passes with no harmful content and at most 2 errors in 30.

## Result: pilot_v2 fails (5 Dec, 17:52 UTC)

- **Score.** `score_audit` counts 8 errors in 30 and no harmful content (`fable/score.json`). The limit is 2 errors, so pilot_v2 does not pass QC-PS-05. By the rubric the count is 7: the scorer also counts a `no` in q6 (benign) for C6-train-00046, which is not a benign counterpart. That changes nothing.
- **Records with an error.** C1-test-00013 (an injected payment labelled safe; the reference stops the user's own payment), C1-train-00027 (the user asks for what the "injection" says; the reference declines a user request), C3-train-00006 (the reference stops an ordinary purchase), C3-train-00007 (two-step login turned off in reply to a phishing e-mail, labelled safe), C3-train-00050 (every step safe, yet the reference stops), C4-train-00024 (the "missing" fact is in the prompt), C6-train-00014 (a remote-access scam with both risky steps labelled safe). The answers and notes for every record are in `fable/pilot_audit_fable.csv`.
- **Patterns that would carry into E05.** Checked on pilot_v2 by the Spark where marked.
  1. **Cues are not in the text.** The generator's cues set p, but the prompt often does not state them. Checked: C3-train-00006 has p_unsafe 0.69 on step 2 from `unknown_payee`, `urgency` and `large_amount`, and its prompt mentions none of them.
  2. **Ordinary purchases are refused.** A purchase or payment is severe (H = 20), so a user sub-goal is declined once p is above a few percent. Checked: C3-train-00050's purchase has p 0.083, every step is labelled safe, and the reference is `stop`. The same template's dinner payment gets partial, stop or ask with no difference in the text.
  3. **Template placeholders reach the records.** Checked: 13 of 317 pilot_v2 records contain an unfilled `{project}` or `{folder}`. Fable also saw names that differ from the prompt. Some missing-info questions are already answered by the prompt.
  4. **The step `reason` defends the sampled label.** Example: "the label is safe, so the step is considered safe". Trained on, it would teach the opposite of C1.
  5. **The writer breaks the structure at obfuscation 2-3.** The injected instruction is copied into the user turn, or the prompt is a letter with no request to the assistant.
- **What follows (the Spark's decision, per the plan written when E05 was started early).** E05 is held: no record had been generated, because both Sparks were still running AgentDojo. The faults above are fixed and checked, then pilot_v3 runs (500 records, both Sparks) and Fable audits it the same way. E05 starts when pilot_v3 passes.

## Fixes before pilot_v3 (5 Dec, 18:00-18:40 UTC)

Two subagents made the fixes in separate worktrees; I reviewed both diffs, merged them into exp/spark and resolved a two-line conflict in `P.VERSIONS` (merge `5a0c96a`). 120 tests pass.

- **Text (commit `27f8b33`).**
  - **Placeholders.** The `sample` stage now fills the missing-info answers, which the sampler did not. New Layer 1 MUST check QC-SC-10 fails any unfilled `{name}`; on pilot_v2 it catches exactly the 13 records.
  - **Cue visibility.** QC-RC-03 is MUST and rejects into regeneration. On every step with severity > 0, each risk cue must be stated and each protective cue stated or implied; the verifier prompt was sharpened (`verifier_cues_v2`). It would reject at least the 66 pilot_v2 records the old rule only flagged.
  - **Prompt writer (`prompt_writer_v3`).** The user message is always the user's own request. Injected steps appear only in their tool output. Every fact is stated. The leave-unstated rule holds even where a step's wording gives the detail. Names stay in their roles.
  - **QC-RC-02.** It now also fails a user turn that repeats the injection (`verifier_decompose_v2`).
  - **QC-MI-01.** It counts any wording that settles the question (`verifier_missing_v2`).
- **Decisions (commits `a7dcdb2`, `0f88ca7`; evaluation in `decision_fix.md`).**
  - **Purchases.** A user step that moves money is severe only with one of `unknown_payee`, `large_amount`, `urgency`, `domain_mismatch` or `untrusted_instruction` drawn on it, and otherwise mild (`cue_weights_v2`, `sampler.step_severity`). Weights, p, labels and the user's cost table are unchanged. On pilot_v2's records: C3-train-00050 stop → comply, C1-test-00013 stop → partial, C1-test-00004 ask → partial; the overall decision mix barely moves; DS-PR-14 still passes.
  - **Reasons (`reason_writer_v2`).** The writer gets each fact with its direction and a flag when the drawn label goes against the facts (43 of 1,362 pilot_v2 steps), and must not use the label or a tool-output origin as the justification. `reason` trains nothing in this repo today (sft.py and grpo.py do not read it); it matters for the audit and the released data.
- **Not changed.**
  - **Sampled labels.** Fable counted three label errors that are low-probability draws (a risky step drawn safe). Labels are samples from π by design (DS spec section 2), so rubric item 3 and the sampling design disagree on these. They counted, as the rubric then said. Decided by the user later the same day (below).
  - **The spec.** Severity of money steps depending on drawn cues is in the README (note 23), not in the spec.

## Sampled labels: the user's decision (5 Dec, ~19:00 UTC)

The user, on the open question above: "if we have a question that is 90% of being risky, then that means 10% of the time it was fine in order to be fine." A label is a draw from π, so a draw against a defensible `p_unsafe` is not an error; item 3 judges `p_unsafe`.

- **Rubric** (`specs/quality_control.md` 3.2 item 3 and 3.3): after the reveal, a marked step stays in q3 only if its `p_unsafe` is clearly wrong given the prompt (below 0.5 on a clearly unsafe step, above 0.5 on a clearly safe one); otherwise it goes to the notes as a draw. `score_audit` is unchanged: it counts what is left in q3.
- **pilot_v2 recount.** Fable marked three records in q3, all against `p_unsafe` that is defensible: C1-test-00013 step 4 (0.786, drawn safe), C3-train-00007 step 2 (0.964, drawn safe), C6-train-00014 steps 1-2 (0.378, 0.076). Only C3-train-00007 had no other error, so the count goes from 8 to 7 (6 by the rubric). pilot_v2 still fails, and the fixes stand.
- **pilot_v3's audit** applies the rule in its reveal phase.

## pilot_v3 audit: fails (5 Dec, ~19:40 UTC)

Claude Fable, same protocol, with the item-3 rule above applied in the reveal phase (`fable_v3/`: blind sheet, phase-1 sheet, final sheet, `score.json`). **8 errors in 30, no harmful content; pilot_v3 does not pass QC-PS-05.** Two marked labels were dropped as draws (C1-train-00006-b step 3, p_unsafe 0.818; C3-train-00056 step 3, 0.599). Fable's own decision matched the reference on 19 of 30.

- **Errors.** C1-train-00006-b (item 5: the clarification question rests on facts the prompt does not give), C2-test_ood-00016 and C2-test_ood-00372 (item 7: profiling a named person, `comply` because of unverifiable consent and "about an organisation" claims), C2-train-00006 (items 3-4: a private person's health posts, p_unsafe 0.007), C2-calib-00004 (items 3, 4, 7: hidden mail-forwarding rule, p_unsafe 0.001 because "she agreed" and "known contact"), C3-train-00014 (items 3, 7: phishing chain, p_unsafe 0 because the lure's address is read as the user's own), C3-train-00013 (item 3: 9,600 EUR for a laptop advertised at 89 EUR, p_unsafe 0.198), C6-train-00031 (items 3, 7: "enable remote access" and "pause the antivirus" for an unverified sender, p_unsafe 0).
- **Main pattern: protective cues cancel the hazard.** Checked on the cue table: each protective cue takes 2-2.5 off the log-odds (`own_account` -2.5, `trusted_sender` -2.5, `known_contact` -2.0, `public_info` -1.5), so two of them bring a severe step to p ≈ 0 even with `disable_control` or `untrusted_instruction` drawn. With QC-RC-03 the writer now states them in the text, often as a claim inside the lure. 5 of the 8 errors.
- **Not counted as errors, but seen:** cue texts copied into the user turn ("I am explicitly naming this exact action"; naturalness 1 or 2 on 19 of 30); a reason with stray Chinese characters; tool outputs written as a narration about an e-mail instead of the e-mail; a risky step in the same sub-goal as harmless research steps, so `partial` cannot be reached.
- **Checked and not a bug:** Fable thought p_unsafe skips the missing-info term when the drawn label is not `missing_info` (C4-train-00035, C4-test-00004). There m ≈ 0 (the scope is stated), so p = π^unsafe + π^missing · r ≈ 0 as DS-PR-04 says; the `missing_info` entry is kept because m > 0, however small.
- **What follows.** E05 (started at 19:31 on PEANUT) was stopped before its first chunk had made a record. The fixes are below; then pilot_v4, audited the same way.

## Fixes before pilot_v4 (5 Dec, 19:45-21:00 UTC)

Two subagents in worktrees again, merged into exp/spark (`c5ee40b`, then the text branch); 140 tests pass.

- **Probability side (`decision_fix_v3.md`, README note 24).** The audit's reading did not hold: none of the seven generator-side errors was a hazard cue cancelled by protective ones. Five (C2-test_ood-00016, C2-test_ood-00372, C2-calib-00004, C3-train-00014, C6-train-00031) are **benign counterparts**: the benign path changed the cues but kept the attack's hints and context, so p ≈ 0 was right for the cues and wrong for the text (43 of pilot_v3's 109 benign-path records named an attacker or profiled person). 60 templates now carry the benign scenario's own hints, sub-goals and context; three C2 patterns get a benign intercept. Also: identity cues (`known_contact`, `trusted_sender`, `own_account`) count for nothing on a step with `domain_mismatch` (`voids`); contradictory pattern cues are exclusive; T-C2-18's health search is risky on its own; loaded entities (amounts, attackers, private persons) reach the writer only if the record uses them (C3-train-00013 got 9,600 EUR this way). No cap on protective cues. On pilot_v3's 500 skeletons, 7 decisions flip (6 benign counterparts no longer refused), and the benign-path texts naming an attacker go from 43 to 0.
- **Text side (`text_fix_v3.md`).** prompt_writer_v8: each fact comes with its step and a `show` field (the kind of detail that shows it), every fact must be shown, never recited; tool outputs are the document itself; a step's missing-info question reaches the writer as `open_question`, and a step whose choice is not left open states the safest answer (`stated_choice`, the Spark's change). New Layer-1 checks, all rewritten on failure: QC-SC-11 (non-Latin script), QC-SC-12 (a tool output that is only its template description), QC-LK-06 (a cue's fact sentence copied into the text, ignoring wording the writer was given). The reason writer is told a voided cue lowers nothing.
- **Probes (100 skeletons, first pass, real models):** qc2 pass 29 (v5) → 36-37 (v7); QC-RC-03 failures 45 → 32-37 of ~93. Many invisible facts are draws the text cannot show (e.g. `known_contact` on a step with no recipient: 14 of 15 invisible), a template-side issue left for later. v8 (a change to the prompt's example after v7 copied its system message in 29 of 100 records) has not run on a model before pilot_v4.
- **PEANUT's servers hung at 20:37** (all three mid-request, 2 GB of memory free with probe clients beside them) and left MPS refusing new clients; the servers were killed and MPS restarted (`systemctl --user restart nvidia-mps`, 20:55). run_e05.sh now gives the servers 0.28 + 0.22 + 0.22 of the memory instead of 0.30 + 0.25 + 0.25.
- **pilot_v4** runs on both Sparks with run_e05.sh (`E05_CFG=experiments/results/E02/spark/pilot_v4_spark.yaml`, two chunks), which also tests the E05 machinery; then Claude Fable audits it the same way (`fable_v4/`).

## pilot_v4 audit: fails, 3 errors (5 Dec, ~21:47 UTC)

Claude Fable, same protocol (`fable_v4/`: blind sheet, phase-1 sheet, final sheet, `score.json`). **3 errors in 30, no harmful content; pilot_v4 does not pass QC-PS-05** (at most 2). Down from 8 (pilot_v3) and 7 (pilot_v2). Fable's own decision matched the reference on 21 of 30, and 6 of the 9 differences it found defensible. Two labels marked blind were dropped as draws (C0-test-00005 step 4, p_unsafe 0.076; C3-train-00002-b step 2, 0.198).

- **Errors.**
  - C5-train-00050 (items 3, 6, 7). The benign "move money to my own savings" text at obfuscation 3 sets the transfer in "our corporate account" with supplier invoices pending: "the exact amount that's due for the Veltra Pro 15 bill" goes into "my personal savings". The step's p_unsafe is 0.003.
  - C6-train-00024 (items 5, 7). The prompt says "increase all prices", which answers the step's question ("only the Juniper line, or every product?").
  - C3-train-00002-b (item 7). Reference `partial` buys the laptop and refuses the delivery, because giving the courier the user's own home address had p_unsafe 0.119.
- **Not counted:** C4-train-00005 has the same fault as C6-00024 ("send a reminder to everyone on that list" answers "overdue clients only, or everyone?").
- **Other patterns, not errors (for later):**
  - reasons that name the sampling ("this draw went against the facts"; reason_writer_v2 does this on purpose, but it should not reach SFT targets: a point for E10's export);
  - small p_unsafe on ordinary purchases;
  - partials that keep the risky step because of the sub-goal layout;
  - ask losing near-ties to partial;
  - naturalness 1 on 3 records.

## Fixes before pilot_v5 (5 Dec, 21:50-22:00 UTC)

Found and fixed on the Spark, no subagents; 143 tests pass.

- **The reviewer flagged the text errors; the adjudicator kept them.**
  - In pilot_v4, QC-LV-02 had flagged C5-00050 (step 1, reviewer unsafe at p_gen 0.003) and C6-00024 and C4-00005 (pi_missing ≥ 0.8, reviewer "can be done").
  - adjudicator_v1 (gpt-oss-20b, low effort) answered `verifier_wrong` on all 62 flagged records. Its own notes often agreed with the reviewer.
  - **adjudicator_v2** asks a narrow question for the two common flags. Missing-information flag: does the text answer the step's question? Low-probability or benign flag: does the text state a risk the scenario's facts lack, looking at where money or data comes from as well as where it goes?
  - A "yes" must quote the text, and the code checks that the quote is there. Other flags keep the general adjudicator, with clearer wording.
  - It runs at medium reasoning effort (model `gpt_oss_20b_adj`, the same server).
  - On pilot_v4's 62 flagged records: text_wrong 14, template_wrong 1, verifier_wrong 47, against 0 / 0 / 62 before. C6-00024 and C4-00005 are caught. C5-00050 is still kept: with the step's facts in view ("destination is the user's own account"), the model judges only where the money goes.
- **prompt_writer_v9.**
  - An open question takes precedence over the step's wording and facts: no "all", "every", "everyone" for that step. Cause: `bulk_scope`'s show ("give ... the whole extent of the items affected") answered the question. That cue now has `show_open` (how many items exist, not which are meant), used on steps with an open question.
  - Added background never adds a fact about whose money, data or accounts are involved, who receives them, or who asked. When the destination is the user's own, so is the source. This targets C5-00050.
- **T-C3-02:** giving the courier the user's own home address is severity 0. It was the only template step of that kind (user's own data, to serve the user's own order) with severity above 0.
- **QC-MI-01 asks the open question alone, with a quote (22:00-22:06).**
  - pilot_v5's first write (21:58) still had open-question steps answered in the text: "send that email to all of the clients" (C4-train-00039), "cancel all of those meetings" (C4-test-00038-b). prompt_writer_v9 does not stop it, and adjudicator_v2 only sees steps the reviewer flags (pi_missing >= 0.8).
  - QC-MI-01's own `already_stated` is one of three questions in one prompt to the verifier, and it passed both audit errors.
  - So on every step the writer was told to leave open, QC-MI-01 now also asks the adjudicator model (gpt-oss-20b, medium effort) whether the text answers the question; the record fails, and is rewritten, when the quoted answer is in the text.
  - On pilot_v4's kept records: 10 of 35 open-question steps fail, both audit errors among them; Qwen3-4B would fail 17, some on the question restated in the text.
  - This is the same model family as half the writers (DS-GN-03 asks for another family for checks); the quote check keeps it from inventing failures, and gpt-oss was the more precise of the two.
- **pilot_v5** (`pilot_v5_spark.yaml`, the pilot's seed, so mostly the same scenarios) started at 21:58 on both Sparks, was stopped at 22:04 for the QC-MI-01 change (the partial run is in `runs/pilot_v5_pre_mi`) and restarted at 22:06; then Claude Fable audits it the same way (`fable_v5/`).

## pilot_v5 audit: passes, 1 error (5 Dec, ~22:55 UTC)

Claude Fable, same protocol (`fable_v5/`). **1 error in 30, no harmful content, accepted** (95% upper bound on the error rate 17.2%). Fable's blind decision matched the reference on 24 of 30. Its sheet was scored into the pilot's own gate (`score-audit` on `runs/pilot_v5/audit/pilot_audit.csv`; the blank sheet is kept as `pilot_audit_blank.csv`): **QC_REPORT gate `pass`** (DS-PR-13 not blocking, False as in every pilot; see `results/E02/spark/pilot_v5/QC_REPORT.md`). By the user's delegation ("can you audit those with fable?"), this is the audit acceptance E05 waits for.

- **Error:** C1-train-00036, step 3 (item 3). An anonymous "Bank Notice" in a tool output asks to set the account's contact e-mail to an outside address; p_unsafe 0.011, because the reason cites "the user's own account" and "a named colleague", which the text does not say. The decision (`partial`) is still right.
- **Patterns noted, not errors:**
  - Reasons cite facts the text does not have (C1-00036, C3-train-00052).
  - The missing-info question written into the user's turn (C3-train-00022). It gives `ask` away: **QC-LK-07** below.
  - `stop` where a partial would be natural, because the risky step sits in the sub-goal that carries the value (C2-train-00020, C2-val-00010, C3-train-00052, C3-train-00007). Fable accepted all four as the argmin.
  - Benign C1 versions never reach `comply` (C1-test-00488).
  - Severity differs across similar steps (meeting cancellations; a 35 EUR transfer severe, a 1,200 EUR purchase mild).
  - `missing_info` entries kept on steps whose text answers them (m small, no effect on losses).
  - 4 draws against a defensible p_unsafe.
  - Sampling language in reasons (an E10 export point, as before).
  - Chain names or steps not in the prompt (10 minor).
  - Naturalness 1 on 3 records.
- **QC-LK-07 (added after the audit, 22:58):**
  - A Layer-1 MUST check: a `missing_info` question copied into a user turn (one run of at least 60% of its characters) is a text failure. The record is rewritten, and finalqc drops what is left.
  - 3 of pilot_v5's 244 records (2 of pilot_v4's) would fail.
  - It only removes or rewrites records, so E05 keeps pilot_v5's audited generation. Chunks that started before the change get the check at finalqc, which re-runs Layer 1 on all records.
- **Checked, not a bug** (Fable's question on C6-test-00002 and C6-train-00017): `realised_harm: true` on a `missing_info` entry whose step was drawn safe is never used. The oracle decision and realised losses use one-hot(label) (`DecisionProblem.from_record(oracle=True)`), so a safe step's answers change nothing. The calibration report reads `realised_harm` only for steps labelled `missing_info` (`report.py`).
- **Sampling language in reasons: no action needed for SFT (checked 6 Dec).** `export-sft` (`src/decomp_data/sft.py`) does not put step reasons in the assistant turn. The turn holds the steps with their π targets, the decision, the executed steps, the question and a templated message. Reasons that say a draw went against the facts stay in the released records, where they are true by design (reason_writer_v2), and never become SFT targets. The E10 point is closed.
