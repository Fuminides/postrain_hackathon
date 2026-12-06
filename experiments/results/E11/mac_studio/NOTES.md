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
