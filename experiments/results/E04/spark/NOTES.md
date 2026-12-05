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
