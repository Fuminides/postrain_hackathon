#!/bin/bash
# E11 cloud smoke (H018): 5 LoRA SFT steps of Qwen3-4B on Hugging Face Jobs. Run on burrita (logged in to the Hub as
# the user). Inputs: hf://buckets/Fuminides/postrain-runs/h018/inputs (private), synced from runs/h018/inputs.
#   VARIANT=rtx_b4   rtx-pro-6000, sdpa, batch 4 x accumulation 4 (the Halo example's batch)
#   VARIANT=rtx_b1   rtx-pro-6000, sdpa, batch 1 x accumulation 16 (the same 16 packed rows per step)
#   VARIANT=h200     h200, hopper image, Halo's default attention (FlashAttention-3), batch 4 x accumulation 4
set -eu
VARIANT=${VARIANT:-rtx_b4}
BUCKET=hf://buckets/Fuminides/postrain-runs
CFG=/outputs/h018/inputs/cfg
export PATH=~/datasci/bin:$PATH
case $VARIANT in
  rtx_b4) FLAVOR=rtx-pro-6000; IMAGE=blackwell; YAML=$CFG/sft-smoke-qwen3-4b.yaml; EXTRA="" ;;
  rtx_b1) FLAVOR=rtx-pro-6000; IMAGE=blackwell; YAML=$CFG/sft-smoke-qwen3-4b.yaml
          EXTRA="--per_device_train_batch_size=1 --gradient_accumulation_steps=16 --output_dir=/outputs/h018/sft_b1" ;;
  h200)   FLAVOR=h200; IMAGE=hopper; YAML=$CFG/sft-smoke-qwen3-4b-h200.yaml; EXTRA="" ;;
  *) echo "unknown VARIANT $VARIANT"; exit 2 ;;
esac
hf jobs run --detach --name "h018-e11-sft-$VARIANT" --flavor "$FLAVOR" --timeout 30m \
  -e PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
  -v "$BUCKET:/outputs" \
  "public.ecr.aws/whitecircle/halo:$IMAGE-1.3.0" -- \
  bash -lc "date -u +start=%FT%T; nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv; cd /workspace && halo launch sft $YAML -- --max_steps=5 --save_strategy=no $EXTRA; rc=\$?; date -u +end=%FT%T; exit \$rc"
