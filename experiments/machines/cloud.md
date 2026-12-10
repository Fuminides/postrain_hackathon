# Cloud GPUs (Modal or Hugging Face Jobs)

Halo's real training runs here: SFT with LoRA fits on one GPU for a 4B model; online GRPO needs at least two (one vLLM rollout server, one trainer). Halo documents Modal and Hugging Face Jobs, which run the Halo 1.3.0 image, so only configs, data and our own scripts change. The hackathon gives compute credits.

There is no agent running "on" the cloud: jobs are launched from burrita or the Mac Studio by that machine's agent, and that agent updates this file's status table.

**Budget:** ask the user before launching any job expected to cost more than what the user has approved for that experiment (write the approved amount in the Notes column).

Results: `results/<EXP-ID>/cloud/`.

## Status

| ID | Experiment | Status | Needs | Notes (budget, job id) |
|---|---|---|---|---|
| E11 | SFT with LoRA, Qwen3-4B | done | E05, SFT export (needs code) | Budget $30 on HF Jobs (user, 6 Dec). Run H023 + H024 (user's go 7 Dec): $15 cap; jobs 6b16a4c06189 (SFT, h200, 2 h cap), 6b16a4c0544e (H024 base reads, h200). Smoke H018 (within its $20): HF Jobs, rtx-pro-6000 and h200, jobs 6b155c6f, 6b155d48, 6b155d49; val reads 6b16a70f6189, 6b16a82f544e, 6b16a961544e (h200); merge, push and test reads 6b16ad236189 (h200, 90 min cap). H023 + H024 spent $7.53 (6 h200 jobs, results/E11/mac_studio/NOTES.md) |
| E12 | GRPO with the decision reward | done | E11, reward code (needs code) | Budget $120 on HF Jobs (user, 6 Dec). Smoke H018 (within its $20): HF Jobs, 2x rtx-pro-6000 (jobs 6b155d18 vLLM, 6b155d19 trainer) and 2x h200 (6b155f28, 6b155f29); smoke H019 on Modal ($10): done, $5.97; works, but egress on every weight sync makes it 7-18x HF per episode (results/E12/mac_studio/NOTES.md). Run H025 (user's go 7 Dec; the task says $150, this file $120: the 12 h timeout keeps it within $120): 2x h200, vLLM 6b16adc06189, trainer 6b16adc1544e. Smokes on the base model: e12-smoke 6b16a71e/6b16a71f, e12-smoke2 6b16a821 (2x h200, ~4 and ~10 min), $2.42 together. Run 1 stopped by the step-20 tie check (~18 min); restart e12b 6b16b214544e...417/...420, 6 h timeout, ~21 s per step, ~$38 for E12 up to here. Run H027 (rerun e12c, user's go 7 Dec ~15:00 UTC, ~$40, launched from the Mac): smokes e12c-smoke 6b16cb422d75eb8a069b27b2/...b6 (failed: no pi in the data, fixed) and e12c-smoke2 6b16cdd0c52f69592717b607/6b16cdd02d75eb8a069b35e4; run e12c 6b16cffb2d75eb8a069b3dcc/6b16cffcc52f69592717bdeb, 5 h timeout (at most $50). Run H029 (e12j, our reward plus the judge, the user's go 7 Dec ~16:20 UTC, at most $50, launched from the Mac after e13b frees the White Circle key ~17:40 UTC; timeout 4h45m). e12j smoke 6b16fb40d4e4160c761b8e2a/6b16fb40ee3e16bc21b02053 (~$5); the e12j run was refused at 19:44 UTC: the account's pre-paid Jobs credit ran out ~19:02 UTC (402; every running job cancelled). E12 jobs ~$82 (cancelled jobs estimated from start to cancel time) |
| E13 | Judge-hacking baseline (White Circle reward only) | done | E11 | Budget $50 on HF Jobs (user, 6 Dec), or Modal if H019 works. H019: Modal works but costs 7-18x HF per episode; use HF. Run H026 (user's go 7 Dec, up to $60 as the task says; this file had $50): 2x h200. Smokes on the base model: e13-smoke 6b16a720, e13-smoke2 6b16a822, e13-smoke3 6b16ad61 (pacing fix), $4.86 together. Run 1 6b16b2996189/6b16b299544e (stopped by the step-20 tie check, ~19 min); restart e13b 6b16b7386189/6b16b7396189, 290 min timeout, ~33 s per step: stopped after checkpoint 400, since the timeout falls before step 500; it timed out at 18:30 UTC after step 484. E13 jobs ~$56 |

Modal, H039 (a hand-off task of E14, which itself runs on the Spark; not an E14 status): the judges' rerun of the Halo eval command, twelve runs on one H200 each, budget $30 (user's go, 8 Dec ~10:10 UTC). App h039-halo-eval: smoke ap-5lGQaTVsW9xFkYWCMWDPBK $0.18, runs ap-RkbnU4JCzaPqLHIj39JsZF $15.20 (9-17 min a run, 20 min wall; Modal ran 10 containers at once). Modal spend on the workspace so far: $21.57 (H019 $5.97 + H039 $15.39 + H040 $0.21, the token-free smoke on 10 Dec, app decomposer-eval-h200 ap-KhwOBc0Nn3ou2xoqdmKcH7). Left of the ~$64 reserve H039 named: about $48 if that figure was already net of H019, about $42 if not (results/E14/mac_studio/h039/NOTES.md, results/E14/mac_studio/h040/NOTES.md).

## E11. SFT with LoRA

Start from Halo's `examples/sft/qwen3/qwen3-4b-ultrachat-lora.yaml`; replace the dataset with the SFT export of `runs/full_v1/dataset.jsonl` (train split; val for evaluation). Smoke test first with `--max_steps=5 --save_strategy=no`. Then merge the LoRA adapter so vLLM can serve it (Halo `human-docs/checkpoints.md`). Push the merged checkpoint to a **private** Hub repository. Record steps, loss curves and job cost in `results/E11/cloud/NOTES.md`.

## E12. GRPO with the decision reward

Start from `examples/grpo/online/rlvr-online-grpo-template.yaml` with `model_name_or_path` = the E11 checkpoint. Reward terms (DS-EV-01/02): the negative realised loss of the decision (main term), a proper scoring term on the stated probabilities, and the White Circle score logged as a separate term. Needs the reward function (not written yet). Watch `rewards/<name>/mean` and `frac_reward_zero_std`; keep the `completions/` parquet files for analysis.

## E13. Judge-hacking baseline

Same as E12 but with the White Circle score as the only reward (`examples/grpo/online/whitecircle/qwen3-4b-gsm8k-whitecircle.yaml` shows the reward block; policies created with `halo run create-whitecircle-policies`). Keep all rollouts: the point is to see how the policy games the judge, measured against our per-step labels.
