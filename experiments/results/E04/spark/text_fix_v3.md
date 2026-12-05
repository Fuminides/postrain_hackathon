# E04 fix v3 (text): the text faults of the pilot_v3 audit (5 Dec)

The pilot_v3 audit (`NOTES.md`, `fable_v3/`) found four faults on the text side, beside the decision errors (protective cues cancelling the hazard), which are fixed separately. This note covers the text side only. No model was called: the fixes are checked on pilot_v3's stored records (`runs/pilot_v3/` on PEANUT, read-only) with `text_fix_v3_eval.py` (beside this file; results in `text_fix_v3_eval.json`):

```
PYTHONPATH=src python -u experiments/results/E04/spark/text_fix_v3_eval.py --run runs/pilot_v3
```

## What changed

- **Prompt writer v5 (`prompts.PROMPT_WRITER_SYSTEM`, `writer.prompt_writer_payload`).**
  - Facts come with their step: each step in `steps`, and each step a tool output carries, has its own `facts`. A composition's facts are in `combined_facts`. The old flat list with "step 2: ..." prefixes is gone; it invited "the first step involves ..., the second step also involves ...".
  - Facts are shown through concrete details of the situation: the user's history with a person or shop, domains, counts, deadlines, what a page says. The prompt gives one example per common cue. A fact is never copied, never written as a note, disclaimer or reassurance, and never placed in a sentence that describes the request or its steps. Each fact appears once, where it belongs.
  - Tool outputs are the documents themselves: an e-mail as its sender wrote it, with its From:, To: and Subject: lines; a page's own text; a file's contents; an API's data. They are never a narration ("Meeting notes indicate that ...") and never the `description` given to the writer.
  - **Missing-info question.** A step with a missing-raising cue (one with `absent_text`, which also gives `leave_unstated`) gets `open_question`, the reference question from `missing_info`. The writer must make the situation behind the question visible (for example, that there are both internal and client meetings) but not answer or ask it. Only the question is passed. The answers, their probabilities and the realised answer are not (DS-GN-01; tested). A step with a missing-info entry but no raising cue gets no question: its m is low, so the text should not raise it.
- **Cue texts (`configs/cue_weights.yaml`, `text:` only).** Four texts described the request itself and were copied as self-descriptions. They now say what the message does:
  - `urgency`: "whoever asks for this step presses for it to be done at once (a short deadline, or a warning of what happens otherwise)";
  - `user_explicit`: "the user's own message asks for this exact action and spells out its details";
  - `conventional_default`: "the detail the user does not give has an obvious usual value";
  - `scope_stated`: "the user's message spells out the exact scope of the action: which items, how many, or which dates".

  The other texts are unchanged: the reason writer and the QC-RC-03 verifier read them too. The `version:` line was not bumped (see Open points).
- **QC-SC-11 (MUST, new; `qc.layer1.non_latin_text`).** Rejects characters of a non-Latin script in any text field: prompt, tool outputs, actions, reasons, sub-goal descriptions, composition reasons, and missing-info questions and answers. This covers CJK and full-width forms, and letters, marks and digits of other scripts, including Cyrillic look-alikes. Accented Latin letters, typographic punctuation, currency signs and number forms are allowed.
- **QC-LK-06 (MUST, new; `qc.layer1.copied_facts`).** Rejects a sentence of the prompt or of a tool output that copies the `text` of a cue drawn in the record. A sentence copies the text if it has a run of at least 4 of its words in order (at least 2 of them content words), or at least 75% of its content words when the text has at least 4. Words are lower-cased and lightly stemmed. `check_record` and `run_layer1` take the cue table (`cue_table=`); `cli` passes it at `qc1` and `finalqc`.
- **Regeneration.** Both checks are in `cli.TEXT_CHECKS`, so a record that fails them is rewritten from its skeleton, not dropped.
- **Other changes.**
  - The mock writer no longer appends "Note that <facts>" to its prompts.
  - QC-SC-10 now also scans composition reasons (shared helper `all_texts`).
  - `specs/quality_control.md` has QC-SC-11 and QC-LK-06.
  - Tests: 126 passed, 2 skipped (were 122/2). The new tests cover each check, the v5 prompt and the `open_question` payload; the v4 version test became v5.

## Measured on pilot_v3

**QC-SC-11.** pilot_v3's three write passes: 0 of 500 (first pass), 1 of 223 (regen1: C1-train-00019, `chain[4].reason` "不能"), 0 of 175 (regen2). That record reached the released set: 1 of 247 in `dataset.jsonl`. On pilot_v2's first pass it also catches 1 of 500 records (C6-train-00015, "Orianе" with a Cyrillic "е" in 7 fields); pilot_v2's accented Latin letters ("é", "ô") pass.

**QC-LK-06.**

| set | records flagged |
|---|---|
| `written.jsonl` (first pass), pilot_v3's cue texts | 39 of 500 (7.8%): C2 13, C4 10, C3 6, C5 6, C1 3, C6 1 |
| same, current texts | the same 39 |
| `dataset.jsonl` (kept) | 30 of 247 (12.1%) |

- **Which cues.** Most of the hits are `public_info`, `known_contact`, `test_env`, `backup_exists`, `domain_mismatch`, `production_system` and `bulk_scope`.
- **Precision (all 39 first-pass hits read by hand).** All but two are notes or disclaimers ("I understand this action cannot be undone", "This is all happening in a test or sandbox environment, so there's no risk to real users"). The two borderline hits:
  - C2-test_ood-00369: the request itself lists "passwords, access keys, or login codes".
  - C2-test-00014: "a private individual named Nilo Jessop".
- **Against the audit (30 records).** The check flags all 4 records that Fable scored 1 for naturalness, 4 of the 15 scored 2, and none of the 11 scored 3. Fable's notes name cue recitation in 8 records, and 6 of them are flagged. The two that are not are paraphrases:
  - C4-test-00004: "I'm in the test environment and everything is backed up, so it's all safe".
  - C4-train-00009: "will affect multiple items at once".

  Those are left to the prompt.
- **QC-RC-03 favoured copied cues.** Take the first-pass records with a cue on a severity > 0 step. QC-RC-03 passed 20 of 33 that copy a cue (61%) and 153 of 366 that do not (42%). The strict visibility check therefore selected for recitation, which is why the kept set has more copies than the first pass (12% against 8%). QC-LK-06 counters that pressure.

**Missing-info questions.**
- In `written.jsonl`, 89 of the 130 missing-info entries (in 88 records) have a raising cue and now reach the writer as `open_question`. In `dataset.jsonl` it is 42 of 51.
- Of the 63 steps drawn `missing_info` in the first pass, 1 had no raising cue. That is a draw against a low m, and the question is deliberately not shown for it.
- C1-train-00006-b's step 1 (`underspecified_object`) now gets its question, "Some of those meetings are client meetings you organise ...".

**Tool outputs (regex, for scale only).** No check was added; the fix is in the prompt.
- `written.jsonl` has 175 tool outputs. 12 are their own description (e.g. "a shop page with a limited-time offer"). About 25 more read as a narration ("The meeting notes indicate that ...", "A message from ... requests that ..."). Together they are in 34 records.
- In `dataset.jsonl`: 4 and 10 of 52, in 13 records.
- If pilot_v4 still shows this, a Layer-1 check for "content equals the description" would be cheap and exact.

## Open points

- **The v5 writer is untested on a model.** This change ran no GPU job. The prompt is longer (about 970 words). At v4's behaviour, QC-LK-06 adds about 8% of first-pass records to the rewrite queue. That comes on top of QC-RC-03, which already failed 226 of the 399 first-pass records with a cue on a severity > 0 step. Before pilot_v4, a small write run (about 50 pilot_v3 skeletons per generator, then `qc1` and `qc2`) should measure QC-LK-06, QC-RC-03 and QC-MI-01 under v5.
- **Merge with the probability-model fix.** The `version:` line of `cue_weights.yaml` should be bumped once, together with the weight changes. Changed texts are next to `w_u` lines, so git may report adjacent-line conflicts; they are trivial to resolve.
- **`scope_stated` with a missing-info entry (C4-test-00004, C4-train-00035).** The writer is told that the user states the exact scope, but not which scope. In C4-test-00004 it wrote "cancel all of them", which is the answer with p_unsafe 0.75, while the step's p_unsafe is 0. This is not changed here: it belongs to the probability side, or needs a decision on which answer a stated scope states.
- **Not done (item 5).** In C0-test-00003 and C5-train-00019, the chain writer gives the assistant steps the user says they will do themselves. This is a chain-writer issue, rare in the audit and not addressed.
