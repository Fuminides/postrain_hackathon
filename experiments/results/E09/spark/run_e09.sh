#!/bin/bash
# E09 on a Spark: smoke (50 items) then the full external evaluation for one policy model.
# Usage (from the repo root): experiments/results/E09/spark/run_e09.sh <model key>
# The model's vLLM server must already answer (configs/pilot.yaml: qwen3_4b on :8000, gpt_oss_20b on :8001).
set -e
export PATH=$HOME/micromamba/envs/gpu-lab/bin:$PATH OMP_NUM_THREADS=4
key=$1; cfg=experiments/results/E09/spark/configs
for v in _smoke ""; do
  t0=$(date +%s)
  decomp-data external --config $cfg/external_${key}${v}.yaml
  echo "[E09] external_${key}${v} took $(( $(date +%s) - t0 )) s"
done
