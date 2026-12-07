#!/bin/bash
# eval_policy reads on Hugging Face Jobs (hand-off tasks H023 and H024): one job, several reads at once (eval_many.py).
#   NAME=e11-eval-base FLAVOR=h200 GPUS=1 TIMEOUT=90m bash launch_eval.sh "<out>,<model>,<adapter or ->,<data>,<seed>" ...
# Run on burrita. The hopper training image has transformers and peft; the repo code is on the bucket.
set -eu
BUCKET=hf://buckets/Fuminides/postrain-runs
FLAVOR=${FLAVOR:-h200}; GPUS=${GPUS:-1}; TIMEOUT=${TIMEOUT:-90m}; BATCH=${BATCH:-32}
export PATH=~/datasci/bin:$PATH
hf jobs run --detach --name "$NAME" --flavor "$FLAVOR" --timeout "$TIMEOUT" \
  -e PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
  -v "$BUCKET:/outputs" \
  public.ecr.aws/whitecircle/halo:hopper-1.3.0 -- \
  bash -lc "nvidia-smi --query-gpu=name,memory.total --format=csv; cd /workspace && python -u /outputs/e11/inputs/cfg/eval_many.py --gpus $GPUS --batch_size $BATCH $*"
