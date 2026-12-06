#!/bin/bash
# E12 cloud smoke (H018): launch the rollout-server job and the trainer job in one Hugging Face Jobs network group.
# Run on burrita (logged in to the Hub as the user). Inputs: hf://buckets/Fuminides/postrain-runs/h018/inputs
# (private), synced from runs/h018/inputs. FLAVOR, TRAIN_IMAGE, GROUP, SUFFIX and CFG pick the hardware, the network group and the run.
set -eu
FLAVOR=${FLAVOR:-rtx-pro-6000}
TRAIN_IMAGE=${TRAIN_IMAGE:-public.ecr.aws/whitecircle/halo:blackwell-1.3.0}
VLLM_IMAGE=public.ecr.aws/whitecircle/halo:vllm-0.32.0-1.3.0
GROUP=${GROUP:-h018-grpo}
TIMEOUT=${TIMEOUT:-60m}
SUFFIX=${SUFFIX:-}          # e.g. -h200: job names, DONE flag and output folder
CFG=${CFG:-/outputs/h018/inputs/cfg/grpo-smoke-qwen3-4b.yaml}
DONE=/outputs/h018/grpo${SUFFIX}_done
BUCKET=hf://buckets/Fuminides/postrain-runs
export PATH=~/datasci/bin:$PATH

hf jobs run --detach --name "h018-e12-vllm$SUFFIX" --flavor "$FLAVOR" --timeout "$TIMEOUT" \
  --network-group "$GROUP" --network-alias vllm \
  -e VLLM_SERVER_DEV_MODE=1 -e NCCL_IB_DISABLE=1 -e NCCL_NET=Socket -e NCCL_DEBUG=WARN -e DONE="$DONE" \
  -v "$BUCKET:/outputs" \
  "$VLLM_IMAGE" -- bash /outputs/h018/inputs/cfg/vllm_serve.sh

hf jobs run --detach --name "h018-e12-trainer$SUFFIX" --flavor "$FLAVOR" --timeout "$TIMEOUT" \
  --network-group "$GROUP" --network-alias trainer \
  -e DONE="$DONE" -e CFG="$CFG" -e OUT="/outputs/h018/grpo$SUFFIX" \
  -v "$BUCKET:/outputs" \
  "$TRAIN_IMAGE" -- bash /outputs/h018/inputs/cfg/trainer.sh
