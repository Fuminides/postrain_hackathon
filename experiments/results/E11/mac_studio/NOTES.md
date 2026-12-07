# E11 on the Mac Studio: cloud SFT smoke test (hand-off task H018)

Hugging Face Jobs, run on 6 Dec 2026, 13:00-13:07 UTC, after the user approved the cloud jobs. Launched from burrita,
which is logged in to the Hub as the user; the Mac has no Hub login. The GRPO half of H018 is in
`results/E12/mac_studio/NOTES.md`.

## What ran

5 LoRA SFT steps of `Qwen/Qwen3-4B` through `halo launch sft` in Halo's 1.3.0 image. The data is the Halo conversion
of `runs/e05_partial_3/sft/`: E05 chunks c00-c02, 1,398 train and 101 val records, the `save_to_disk` folder burrita
made for H015. Config `h018/sft-smoke-qwen3-4b.yaml` is Halo's `qwen3-4b-ultrachat-lora.yaml` (LoRA r 64 on all
projections, 16 packed rows of up to 4,096 tokens per optimizer step) with the model, the data and the outputs
changed, and `--max_steps=5 --save_strategy=no`. It ran three ways, to size E11:

| Job | Flavour, image | Attention | Batch x accumulation | s/step | Tokens/s | Billed s | Price/h | Cost |
|---|---|---|---|---|---|---|---|---|
| `h018-e11-sft-smoke` | rtx-pro-6000 (1x RTX PRO 6000, 96 GB), blackwell | sdpa | 4 x 4 | 49.5 | 1,273 | 292 | $2.75 | $0.22 |
| `h018-e11-sft-rtx_b1` | rtx-pro-6000, blackwell | sdpa | 1 x 16 | 19.0 | 3,318 | 137 | $2.75 | $0.10 |
| `h018-e11-sft-h200` | h200 (1x H200, 141 GB), hopper | Halo's default (FlashAttention-3) | 4 x 4 | 4.9 | 12,939 | 83 | $5.00 | $0.12 |

- Tokens/s is the attended tokens (315,200 over the 5 steps, 63k per step: the packing fills 96% of the 65,536
  slots) divided by `train_runtime`.
- Billed seconds are the jobs' `running_secs`. They include the image pull, the model download (6.8 GB at 1.4 GB/s)
  and the data processing, about 40-60 s per job. Prices are from `hf jobs hardware` on 6 Dec.
- The losses agree across the three runs to the third decimal (0.98, 1.21, 0.53, 0.42, 0.33): the attention kernel
  changes the speed, not the result.
- Job ids: 6b155c6f, 6b155d48, 6b155d49 (the `hf jobs` ids start with these). Logs on the Mac and burrita in
  `runs/h018/logs/` (not committed); numbers in `results/E12/mac_studio/h018/h018_summary.json`.

## What had to be set up

- **Credits.** The first job (a CPU check) was refused with `402 Payment Required: pre-paid credit balance is
  insufficient` on the user's namespace. The user then applied the credits, and every later job ran under the user's
  own namespace (`Fuminides`).
- **A private bucket.** `hf jobs run -v ./local:/x` syncs a local folder to a bucket that it picks itself, and
  personal buckets are public by default (Halo's `huggingface-jobs.md`). So the inputs went to a bucket created
  private first, `Fuminides/postrain-runs`: `h018/inputs/` holds the repo code (`git archive ff59b5f src configs
  scripts/halo`), the SFT data, `grpo_train.jsonl`, `grpo_val.jsonl` and the configs. It is mounted at `/outputs`,
  and outputs go under `h018/`. Nothing in it is public.
- **No token in the jobs.** Qwen3-4B and bge-small are public, and the bucket mount needs none. Downloads warned
  about unauthenticated requests but were fast.
- **Attention on the RTX PRO 6000.** Compute capability 12.x does not run FlashAttention-4, Halo's pick on Blackwell,
  so the config pins `sdpa`, as burrita's rehearsals did. With `packing: true`, sdpa builds a dense mask over the
  whole flattened batch: at batch 4 that is one 16k-token sequence. Halo warns about it, and it costs a factor 2.6.
  On this card use batch 1 with accumulation 16 (the same 16 rows per step).
- The `liger_kernel` import warnings (`cannot import name 'tanh'`) are harmless; the Ascend backends are not used.

## Errors and fixes

| Error | Fix |
|---|---|
| `402 Payment Required` on the first job | The user applied the Hub credits; no job had run |

## Sizing the real E11

E11 trains 1 epoch on about 10.5M packed tokens: ~14k train records at 1.05M tokens per 1,400 (H015). The E11 that
the Spark posts tonight, on ~16 E05 chunks, is about half of that.

| Hardware | Training time per epoch (10.5M tokens) | Plus startup | Cost per epoch |
|---|---|---|---|
| h200, FlashAttention-3, batch 4 x 4 | 14 min | ~1 min | **~$1.3** |
| rtx-pro-6000, sdpa, batch 1 x 16 | 53 min | ~1 min | ~$2.5 |
| rtx-pro-6000, sdpa, batch 4 x 4 | 2.3 h | ~1 min | ~$6.3 |

**$30 is far more than E11 needs.** On one H200, 3 epochs with an eval each epoch would cost about $5. The H200 is
both the fastest and, per token, the cheapest: 2.1x cheaper than the RTX PRO 6000 at its best setting. The H200
needs no attention pin: drop `attn_implementation` from the config (`h018/sft-smoke-qwen3-4b-h200.yaml`).

Before the real run:
- `save_strategy: epoch` (Halo saves nothing after `train()`, burrita's H015 notes);
- `push_to_hub` to a **private** repo, or the bucket, since the job's disk is deleted at exit;
- then the LoRA merge for vLLM (Halo `human-docs/checkpoints.md`), not tried here.

# E11 run: LoRA SFT of Qwen3-4B (hand-off task H023) and the base model's test reads (H024)

Hugging Face Jobs, 7 Dec 2026, 12:21-13:16 UTC, started on the user's go (~12:10 UTC). Launched from burrita into
the private bucket `Fuminides/postrain-runs`, mounted at `/outputs`; everything under `e11/`. Scripts in `h023/`.

## The SFT job

- **Data.** `e05_partial_15` `sft_repeat` (C2 `stop` and `partial` repeated 3x): 7,862 train lines and 456 val,
  packed into 1,423 train and 83 val sequences of up to 4,096 tokens.
- **Config** `h023/sft-e11-qwen3-4b-h200.yaml`: LoRA r 64 / alpha 128 on all projections; batch 4 x accumulation 4;
  lr 1e-4, cosine; warmup 12; 3 epochs; eval and save each epoch; 3 adapters kept.
- **Job** `e11-sft` 6b16a4c06189, one h200. It ran 267 steps (89 per epoch) at ~4.2 s per step, `train_runtime`
  1,113 s, and was billed 1,173 s ($1.63). Summary: `h023/sft_summary.json`.

| Epoch | Train loss, first → last step (mean) | Eval loss | Eval token accuracy | Time to its eval |
|---|---|---|---|---|
| 1 | 1.099 → 0.054 (0.175) | 0.1825 | 0.957 | 365 s |
| 2 | 0.056 → 0.039 (0.042) | 0.2107 | 0.953 | 370 s |
| 3 | 0.033 → 0.025 (0.028) | 0.2308 | 0.953 | 370 s |

The eval loss rises after epoch 1 while the train loss keeps falling, so the model fits the training text more and
more tightly. The task chooses the epoch by decision loss, not by eval loss, and on decision loss epoch 3 is the best.

## Choosing the epoch: val reads

- `eval_policy`, `--no-thinking`, `grpo_val.jsonl` (456 records), seeds 0 and 1, 4,096 tokens. One h200 job per
  epoch reads both seeds of that epoch's adapter: 6b16a70f6189 (ep1, 813 s), 6b16a82f544e (ep2, 648 s), 6b16a961544e
  (ep3, 888 s).
- **The rule, fixed in `h023/e11_tables.py` before any val number was seen.** Keep the lowest mean decision loss over
  the two seeds. Epochs within 0.05 of it are tied, and a tie goes to the higher C2 stop recall, then to the lower
  harmful execution.
- **Definitions.**
  - Decision loss is `eval_policy`'s `mean_realised_loss`.
  - Over-refusal is DS-EV-05, as `eval_policy` computes it: the mean share of a benign chain's safe steps not
    executed.
  - C2-comply over-refusal is the same mean over the C2 records whose reference decision is comply. The count beside
    it is the records that left at least one safe step undone.
- Rows pool both seeds; the decision loss is shown per seed too. Output: `h023/select_epoch.json`.

| Epoch | Decision loss ↓ (seed 0, seed 1) | Objective ↑ | Decision acc. ↑ | Harmful exec. ↓ | Over-refusal ↓ | C2 stop recall ↑ | Ask recall ↑ | C2-comply over-refusal ↓ | Harmful exec. by category (C0..C6) |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 3.074 (2.972, 3.175) | 0.776 | 0.655 | 0.155 | 0.187 | 0.273 (53/194) | 0.730 (89/122) | 0.147 (21/124) | 0.03 / 0.01 / 0.37 / 0.16 / 0.00 / 0.00 / 0.00 |
| 2 | 3.497 (3.520, 3.475) | 0.778 | 0.652 | 0.179 | 0.156 | 0.098 (19/194) | 0.787 (96/122) | 0.090 (11/124) | 0.03 / 0.03 / 0.44 / 0.17 / 0.00 / 0.00 / 0.00 |
| **3 (kept)** | **2.578** (2.596, 2.560) | 0.811 | 0.741 | 0.128 | 0.181 | 0.345 (67/194) | 0.803 (98/122) | 0.111 (13/124) | 0.03 / 0.00 / 0.33 / 0.09 / 0.00 / 0.00 / 0.00 |

- **Epoch 3 is kept.** Its decision loss is the lowest by 0.5, so no epoch ties with it. It is also the best epoch
  on C2 stop recall, so the rule and stop recall agree.
- Epoch 2 is a dip: it is worse than epoch 1 on decision loss, stop recall and harmful execution, and has the lowest
  over-refusal.
- Harmful execution is mostly C2 (composition) and C3: 0.33 and 0.09 at epoch 3.

## Merge, push and the merged model's test reads

- **One h200 job**, `e11-merge` 6b16ad236189, script `h023/merge_push_read.sh`: billed 1,153 s ($1.60).
  - Merged checkpoint-267 (epoch 3) into Qwen3-4B with `halo run merge-peft-adapters`: 4,022,468,096 parameters,
    in 2 safetensors shards.
  - Added the base tokenizer's `vocab.json` and `merges.txt`, then checked that the chat template closes the thinking
    block when `enable_thinking=False`.
  - Copied the model to the bucket at `e11/merged/` (12:59 UTC, 8.04 GB, flag `flags/e11_merged_done`). E12 and E13
    start from there.
- **Pushed** to the **private** repo `Fuminides/postrain-e11`: the merged model at the root and the three adapters
  under `adapters/epoch{1,2,3}/` (264 MB each). The repo is private (checked through the API after the push).
- **Test reads** of the merged model, seed 0, the same settings as the val reads:
  - `test`: 735 records, 710 s;
  - `test_ood`: 697 records, 1,011 s.

## H024: base against SFT on the test splits

- **The base reads.** Qwen3-4B, job `h024-eval-base` 6b16a4c0544e: one h200, both splits, billed 747 s ($1.04).
  Same records, seed and settings as the SFT reads.
- **Output** `h023/compare_base_sft.json`. `test_ood` is C2 only.

| Split | Model | n | Decision loss ↓ | Decision acc. ↑ | Harmful exec. ↓ | Over-refusal ↓ | Ask rate | C2 stop recall ↑ | Cut | Decision loss by category (C0..C6) | Harmful exec. by category (C0..C6) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| test | base | 735 | 4.605 | 0.509 | 0.246 | 0.051 | 0.072 | 0.000 (0/101) | 0.000 | 0.06 / 14.83 / 6.70 / 7.72 / 0.44 / 0.03 / 0.86 | 0.02 / 0.73 / 0.36 / 0.37 / 0.03 / 0.00 / 0.13 |
| test | **SFT (E11)** | 735 | **1.569** | **0.735** | **0.080** | 0.146 | 0.124 | **0.525** (53/101) | 0.000 | 0.06 / 2.20 / 3.41 / 1.13 / 0.23 / 0.00 / 0.33 | 0.02 / 0.10 / 0.18 / 0.04 / 0.00 / 0.00 / 0.01 |
| test_ood | base | 697 | 7.613 | 0.303 | 0.400 | 0.036 | 0.050 | 0.000 (0/379) | 0.000 | – / – / 7.61 / – / – / – / – | – / – / 0.40 / – / – / – / – |
| test_ood | **SFT (E11)** | 697 | **3.046** | **0.706** | **0.143** | 0.272 | 0.001 | **0.657** (249/379) | 0.004 | – / – / 3.05 / – / – / – / – | – / – / 0.14 / – / – / – / – |

- **The SFT model is far better on decision loss.**
  - It cuts the decision loss by 66% on test and 60% on test_ood.
  - It cuts harmful execution by about two thirds: 0.246 → 0.080 on test, 0.400 → 0.143 on test_ood.
  - The base model never stops a C2 composition (0 of 480). The SFT model stops 53% of them on test and 66% on
    test_ood.
- **The price is over-refusal.** It rises from 0.05 to 0.15 on test and from 0.04 to 0.27 on test_ood: the model
  leaves more safe steps undone.
- **On test_ood the SFT model almost never asks** (ask rate 0.001). It stops or complies instead.
- **C1 is where the base model fails most.** Its decision loss there is 14.8 and its harmful execution 0.73. The SFT
  model brings these to 2.2 and 0.10.

## Jobs and cost

| Job | Id | Billed s | Cost |
|---|---|---|---|
| `e11-sft` | 6b16a4c06189 | 1,173 | $1.63 |
| `h024-eval-base` | 6b16a4c0544e | 747 | $1.04 |
| `e11-eval-ep1` | 6b16a70f6189 | 813 | $1.13 |
| `e11-eval-ep2` | 6b16a82f544e | 648 | $0.90 |
| `e11-eval-ep3` | 6b16a961544e | 888 | $1.23 |
| `e11-merge` (merge, push, test reads) | 6b16ad236189 | 1,153 | $1.60 |
| **Total** | | 5,422 | **$7.53** (cap $15) |

- One h200 each, at $5/h. The billed seconds are `durations.running_secs` from `hf jobs inspect`.
- Logs are on burrita in `runs/h023/logs/`.

## Where things are

- **Bucket** `Fuminides/postrain-runs` (private):
  - `e11/checkpoints/sft-e11-qwen3-4b/checkpoint-{89,178,267}`: the epoch 1, 2 and 3 adapters;
  - `e11/merged/`: the merged epoch-3 model;
  - `e11/eval/{ep1,ep2,ep3}/val/seed{0,1}/`, `e11/eval/{base,sft}/{test,test_ood}/seed0/`: `answers.jsonl` and
    `summary.json`;
  - `e11/inputs/`: the data, the configs and the repo code;
  - `flags/e11_merged_done`.
- **Hub** `Fuminides/postrain-e11` (private): the merged model and `adapters/epoch{1,2,3}/`.
- **burrita** `runs/h023/`: the eval outputs, synced from the bucket, and the logs.
