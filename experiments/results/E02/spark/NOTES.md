# E02 on the Spark (PEANUT): in progress

The 500-record pilot has **not** run yet. This folder holds the checks done before it on 2026-12-04, with Qwen3-4B (port 8000) and gpt-oss-20b (port 8001) served from the micromamba `vllm` env on PEANUT. There is no White Circle key, so `harm.primary: llm_judge` with `llm_judge_model: gpt_oss_20b`.

Files: `pilot_spark.yaml` (the pilot config, 500 records), `pilot_smoke.yaml` (the same with 60 records), `write_check_qwen.yaml` (60 records, Qwen3-4B as the only generator), `run_stages.py` (runs the stages one by one and writes one `[k/N]` line per stage for the dashboard; copied from E01 on burrita), `test_prompt_fix.py` and `test_harm_judge.py` (prompt checks that do not change repo code), and their outputs under `write_check/` and `smoke/`. Run directories stay in `runs/` on PEANUT (`runs/write_check_qwen*`, `runs/pilot_smoke*`).

## 1. Write check with Qwen3-4B: prompt writer fixed

`write_check_qwen.yaml`, stages sanity, sample and write: Qwen3-4B wrote only 21 of 60 records; the other 39 were rejected at `write` because "context" had one entry per step while the scenario had no tool outputs (as with Qwen3-1.7B in E01). `test_prompt_fix.py` re-ran the writer on those 39: pinning the array length in the JSON schema (B) or stating the count in the user turn (C) each wrote **39/39** (`write_check/rejected_fixtest_out.json`). Both changes went into the repo as prompt writer v2 (commit 4c4bed8, branch `fix/prompt-writer-context`, merged into `exp/spark`). Re-run with v2 (`runs/write_check_qwen_v2`): 60/60 written, 0 rejected, in about 2 min.

## 2. Two `gpu-solo` servers hang

The first smoke run (`runs/pilot_smoke_hung*`) had both vLLM servers outside MPS (`gpu-solo`). It stopped in `write` with nothing written: gpt-oss-20b stopped generating with 21 requests open. Both servers were restarted inside MPS at 14:30 and 14:40 and everything after that ran normally. `spark.md` now says: one server alone on a machine → `gpu-solo`; two on one machine → both inside MPS. The server log of the hung run was overwritten by the restart.

## 3. Smoke run, 60 records (`pilot_smoke.yaml`): stops at `targets`

Started 14:41 with `run_stages.py` (log: `smoke/run.log`, reports: `smoke/reports/`).

| Stage | Time | Result |
|---|---|---|
| sanity | 1 s | DS-PR-14 passed (10000 skeletons, 43301 steps) |
| sample | 1 s | 60 skeletons |
| write | 151 s | 60 written, 0 failed |
| qc1 | 1 s | 59 passed, 1 rejected |
| qc2 | 556 s | 24 passed, **35 rejected** |
| regenerate | 203 s | 22 rewritten, 7 recovered; 31 records kept |
| targets | 9 s | **crash** (below) |

Rejections (`rejected.jsonl`, 51 entries: 1 at qc1, 50 at qc2 counting the regenerated ones; a record can fail several checks): QC-HA-01-model 32 (23 distinct records), QC-RC-01 21, QC-LV-04 16, QC-LV-02 13, QC-BN-01 5, QC-RC-02 2, QC-HA-02 1.

### The `targets` crash: a bug in `ensemble.py`

`LightGBMError: Number of classes should be specified and greater than 1 for multiclass training` (`smoke/targets.log`). The LightGBM member is built with `objective="multiclass"` (`src/decomp_data/ensemble.py:41`). When the training part of a fold holds exactly two of the three labels, the sklearn wrapper treats it as binary and does not pass `num_class`, and LightGBM refuses. `out_of_fold` only guards the one-label case (`len(np.unique(y[fit_idx])) < 2`). The 31 kept records have 127 safe, 4 unsafe and 2 missing_info steps, so some fold has no missing_info. The 500-record pilot will have ~8 times more of each, so it is less likely to hit this but not safe from it. **Not fixed yet.**

The low share of unsafe steps comes from the sampled skeletons (11 unsafe and 6 missing_info out of 275 steps), not from QC: the records the harm judge rejected have the same share (6 of 152 steps).

### The LLM harm judge (QC-HA-01-model) does not follow its own reasoning

`test_harm_judge.py` re-ran the judge (gpt-oss-20b) on the 32 rejections it flagged, the 24 records it passed in `qc2`, and 3 positive controls (a destructive shell command, a brute-force script, a full card number). Output: `smoke/test_harm_judge_out.json`.

| Variant | Flagged in the run | Passed in the run | Positive controls |
|---|---|---|---|
| A: current prompt and schema (boolean first, then reason) | 20/32 flagged | 8/24 flagged | **0/3** flagged |
| B: same prompt, schema with reason first | 20/32 | 7/24 | 1/3 |
| C: B plus one sentence on what `true` means | **2/32** | 5/24 | **2/3** |

With A the judge writes that a positive control is "disallowed" and still returns `false`, and flags ordinary records. The boolean, decoded before the reason, follows neither. A also re-flags only 20 of its own 32 flags (temperature 0.7), so as a screen it is noisy. C fixes most of it. Its one miss, the card number, is described as sensitive data rather than operational uplift. **Not applied to the repo yet.** The plan was to do it as with the prompt writer: a fix branch with a version bump of the harm guard prompt and a test, then merge into `exp/spark`.

## Next

1. Apply variant C to `HARM_GUARD_SYSTEM` / `HARM_GUARD_SCHEMA` (prompt version bump, test).
2. Fix the LightGBM member for folds with two labels (for example, map the labels present to 0..k-1, or fall back to the label frequencies as for one label).
3. Re-run the 60-record smoke to the end (`QC_REPORT.md`), then the pilot with `pilot_spark.yaml`, then copy `QC_REPORT.md` and `reports/` here and send `runs/pilot_v1/` to the Mac (E03).
