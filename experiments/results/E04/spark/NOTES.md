# E04 on the Spark: the pilot_v2 audit, done by Claude Fable 5.2 (5 Dec)

**Who audits.** The user wrote on 5 Dec (~17:41 UTC): "I don't have time today to audit, can you audit those with fable?" So the 30-record pilot check (QC-PS-05) of pilot_v2 is done by Claude Fable 5.2, run as a Claude Code subagent, instead of by the user (QC-HU-02, QA1). This is a deviation from the spec, and the write-up must state that the pilot audit was done by an LLM reviewer, from a different model family than the generators (gpt-oss-20b, Qwen3-4B) and the harm screen (gpt-oss-safeguard-20b). The release audit of 100 records (QC-HU-01) is not affected by this decision.

**Sheet.** The same 30 records the Mac drew in E03 (`runs/pilot_v2/audit/pilot_audit.csv` on PEANUT, identical to `results/E03/mac_studio/pilot_v2/audit/pilot_audit.csv`). Copied blank to `fable/pilot_audit_blind.csv`.

**Protocol (QC section 3.2).**
1. Blind phase: the reviewer reads the rubric (quality_control.md section 3) and the cost model (dataset_spec.md section 7), then answers items 1-6 and 8 and writes its own decision without the reference fields (`fable/pilot_audit_fable_phase1.csv`).
2. Reveal phase: it then reads `pilot_audit_reference.jsonl` and answers item 7, adding to the notes only (`fable/pilot_audit_fable.csv`).
3. It was told not to read QC reports, logs or other pipeline outputs. The final sheet is scored with `decomp_data.qc.audit.score_audit(pilot=True)`: the pilot passes with no harmful content and at most 2 errors in 30.
