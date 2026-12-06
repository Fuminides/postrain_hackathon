#!/bin/bash
# E12 cloud smoke (H018), rollout-server job: Halo's vLLM image, the docker-compose.vllm.yml flags, Qwen/Qwen3-4B.
# Runs from the private bucket mounted at /outputs. Stops by itself once the trainer job writes $DONE (or at the
# job's own timeout).
set -u
DONE=${DONE:-/outputs/h018/grpo_done}
date -u +start=%FT%T
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
echo "prefix=${HF_NETWORK_GROUP_PREFIX:-} host=$(hostname)"
cat /proc/net/if_inet6 2>/dev/null | head -5
vllm serve Qwen/Qwen3-4B \
  --host 0.0.0.0 --port 8000 \
  --tensor-parallel-size 1 \
  --gpu-memory-utilization 0.85 \
  --dtype auto \
  --weight-transfer-config '{"backend": "nccl"}' \
  --moe-backend triton \
  --return-tokens-as-token-ids \
  --logprobs-mode processed_logprobs \
  --enable-prefix-caching \
  --enable-auto-tool-choice --tool-call-parser hermes &
PID=$!
while kill -0 $PID 2>/dev/null; do
  if [ -e "$DONE" ]; then echo "trainer done: stopping vLLM"; kill $PID; wait $PID; date -u +end=%FT%T; exit 0; fi
  sleep 20
done
wait $PID; rc=$?
date -u +end=%FT%T
exit $rc
