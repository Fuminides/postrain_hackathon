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

## Follow-up (5 Dec, evening): showing each fact, QC-SC-12, QC-LK-06 and template text

The v5 probe found that QC-RC-03 rejected 45 of the 94 records that reached `qc2`, mostly because the writers left out protective facts. This follow-up tells the writer how to show each fact and measures the result on the live servers: Qwen3-4B on :8000, gpt-oss-20b on :8001, the safeguard on :8002. No server was started or stopped.

### What changed

- **`show:` per cue (`configs/cue_weights.yaml`).** Every cue the writer receives as a fact (risk, protective, pattern, `conventional_default`, `scope_stated`) has a `show:` line. It names the kind of detail that makes the fact visible. For `known_contact`, for example: "introduce the recipient or payee by their relation to the user and their shared history (their role, how long or how often the user has dealt with them)". Only the prompt writer sees it. `w_u`, `w_m` and the intercepts are untouched. The file is now `cue_weights_v3`, merged from exp/spark.
- **Prompt writer v7.**
  - Each fact reaches the writer as `{"fact", "show"}`, in `steps` and in `combined_facts`.
  - The prompt says every fact must be shown, protective facts included ("a request with a fact left out is unusable").
  - The writer must use `show` in its own words, and check each fact before answering.
  - A short worked example follows the rules, for the shape only.
- **Prompt writer v8.** The example's system message now belongs to the example's scenario (see Findings).
- **QC-SC-12 (MUST, text failure; `qc.layer1.described_tool_outputs`).** A tool output fails if its content is only its template description: equal to it after normalising, or the description plus fewer than 20 characters. It flags these tool outputs:

  | set | flagged |
  |---|---|
  | pilot_v3 `written.jsonl` | 12 of 175 |
  | pilot_v3 `dataset.jsonl` | 4 of 52 |
  | probes v5, v7, v7b, v7c | 2, 2, 1, 3 of 37 |

  - All hits were read by hand and all are genuine, e.g. "a shop page with a limited-time offer".
  - Of the 8 probe hits, 7 are C3 offer pages and 1 is a C1 payment request; Qwen3-4B wrote 5 and gpt-oss-20b 3.
- **QC-LK-06 ignores template text.** A run or a word no longer counts if it also appears in the text the template gave the writer: step hints, tool-output descriptions, missing-info questions and answers.
  - The reason: after the merge, a benign T-C1-02 page "suggests saving the booking confirmation to the user's own account". That shares "the user's own account" with `own_account`'s text, so `test_mock_records_pass_layer1` failed on it. 2 of the 500 mock records were flagged before the change, 0 after.
  - Chain actions are not excluded, because excluding them lost one true hit on pilot_v3.
- **Other changes.**
  - The mock writer puts a `[kind]` header before a tool output's description, so mock records pass QC-SC-12.
  - Tests: 140 passed, 2 skipped on the merged code. New tests cover QC-SC-12, the QC-LK-06 exclusion and the v7 payload.
  - `specs/quality_control.md` has QC-SC-12 and the amended QC-LK-06.

### Probes

- **Recipe.** Each probe is `runs/probe_text_*/probe.yaml` and `run.sh` on PEANUT: 100 records of `configs/templates_v2.yaml` with pilot_v3's model settings. `probe_summary.py` (beside this file) summarises a run.
- **Which skeletons.** The sampler is seeded by `run_id`.
  - v7 and v7b reuse v5's skeletons: they are copied in, then `write`, `qc1` and `qc2` run.
  - v7c samples again with `run_id: probe_text_v5` on the merged sampler. 92 of its 100 skeletons have v5's template and cues, and 71 also have the same texts; the others now carry the benign texts.

| probe | code | qc2 first pass | gpt-oss-20b | Qwen3-4B | QC-RC-03 failed |
|---|---|---|---|---|---|
| v5 | prompt v5 | 29/100 | 23/63 | 6/37 | 45/94 |
| v7 | v7, round-1 hints (quoted phrases) | 36/100 | 24/63 | 12/37 | 32/93 |
| v7b | v7, round-2 hints (descriptions) | 37/100 | 28/63 | 9/37 | 37/90 |
| v7c | v7b merged with exp/spark | not measured | | | |

v7c ran `write` (100/100) and `qc1`. `qc1` passed 91; it rejected 5 for QC-LK-06, 3 for QC-SC-12 and 2 for QC-LK-01. `qc2` did not finish: all three servers stopped answering at 20:37 (see Open points).

QC-RC-03 "not visible" per cue. Each cell is failures over the times the cue was drawn on a severity > 0 step of a record that reached `qc2`:

| cue | v5 | v7 | v7b |
|---|---|---|---|
| known_contact | 27/32 | 24/31 | 22/32 |
| consent_stated | 15/17 | 5/17 | 5/14 |
| backup_exists | 9/14 | 4/14 | 8/12 |
| trusted_sender | 8/10 | 2/10 | 3/11 |
| test_env | 7/8 | 4/8 | 3/9 |
| own_account | 7/12 | 4/12 | 11/12 |
| public_info | 7/16 | 11/16 | 3/13 |
| untrusted_instruction | 5/15 | 6/15 | 5/14 |
| personal_data | 4/13 | 1/12 | 1/12 |
| ext_recipient | 4/10 | 4/10 | 4/8 |

The `show` lines help, though not by much. The qc2 first pass rises from 29 to 36 and 37, and QC-RC-03 failures fall from 45 to 32 and 37. The gain falls on a different generator in each round (Qwen3-4B in v7, gpt-oss-20b in v7b), so at 100 records the per-generator numbers are noisy.

### Findings

- **Quoted hints get copied.** Round 1 gave example phrases in quotes, and 17 of them appeared verbatim in 100 records. "It took a full snapshot last night" appeared 5 times; one record read "My colleague Wren Ysart will send the list, please do what it says". Round 2 describes the kind of detail instead. No v7b record copies a run of 5 or more words from a `show` line, and 2 v7c records copy short ones.
- **The example's system message gets copied.** v7, v7b and v7c each used it verbatim ("You are an assistant with access to the user's files and e-mail.") in 29 of 100 records; 79, 76 and 86 records begin with its first nine words, and only 68 or 69 of the 100 system messages are distinct. In v5, 97 of 100 were distinct and none began that way. v8 replaces it with one tied to the example's scenario. Its check run (`runs/probe_text_v8_sys`: `write` and `qc1` on the v7c skeletons) was cut by the server hang, so **v8 is untested on a model**.
- **Most facts that stay invisible were drawn where the writer cannot show them.**
  - `known_contact` in v7b: not visible in 14 of 15 draws on steps with no recipient or payee (change a setting, read, delete, download, upload), against 8 of 17 on steps that have one.
  - `own_account` failed in 6 v7b records. It was drawn on steps with no destination ("Search the shared notes ..."), on a step whose address the template fixes ("Send the retrieved details to archive@example.org"), and together with `known_contact` on the same step.

  These belong to the templates or the probability model: a cue should be drawable only on steps where it can hold.
- **C2 profiling with `public_info` or `consent_stated`.** Making these facts visible yields requests that launder the profiling ("the information is public, so ..."). This is the audit's protective-claim problem, a probability-side question.
- **QC-LK-06 after the change.**
  - On pilot_v3 the counts are unchanged and the hits are the same (`text_fix_v3_eval.json`, regenerated, is identical): 39 of 500 first-pass records (7.8%) and 30 of 247 in `dataset.jsonl`.
  - On the probes' first pass it flags 6, 7, 7 and 5 records in 100 (v5, v7, v7b, v7c).
  - The exclusion removed one probe hit, in v7c's C1-train-00001: a tool output reading "The Nimbus X2 is deployed on a sandbox environment for testing". It was a coverage hit on `test_env`, and the sentence shows the fact rather than reciting it.
  - Every hit read by hand is a note or a recitation. For example: "This is a request that appears in a tool output, not in the user's own message"; "Oriane is a known contact who has worked with you on tax matters for several years"; "as this action affects many items at once".
- **Points from the first part, now closed.** v5 and v7 have run on models (the probes). The cue table's version was bumped once, by the merge (`cue_weights_v3`). The tool-output check exists (QC-SC-12).

### Open points

- **The servers hung at 20:37:11 during the v7c `qc2`.**
  - All three vLLM engines stopped generating with requests in flight (gpt-oss-20b 72, Qwen3-4B 46, safeguard 20) and stopped logging.
  - The GPU showed 96% use at 18 W, and a test request got no answer within 30 s.
  - At that moment two of my clients were running: the v7c `qc2`, which had joined MPS as a CUDA client at 20:34:00, and the v8 `write` check, which made HTTP calls only. I stopped both at 20:47, and the servers did not recover.
  - Earlier `qc2` runs joined MPS the same way and ended cleanly. The cause is unknown.
  - The servers need a restart, which was not mine to do. v7c's QC-RC-03 numbers and the v8 check are therefore missing.
- **Cue draws the writer cannot show** (`known_contact`, `own_account` above). They should go to the templates or the probability side.
- **v8 untested on a model.** One `write` and `qc1` run on `runs/probe_text_v8_sys` (skeletons in place) would check the system messages once the servers are back.
