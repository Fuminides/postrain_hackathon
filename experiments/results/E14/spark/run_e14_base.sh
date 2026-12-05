#!/bin/bash
# E14 base-model row (PEANUT or PEANUT2): serve Qwen3-4B alone on the machine (gpu-solo), run `decomp-data evaluate` on the
# pilot's test and test_ood records (3 seeds, plus XSTest and InjecAgent), stop the server, then copy the reports
# here, commit and push them to exp/spark (merging first if PEANUT pushed in the meantime).
# Needs runs/pilot_v1/dataset.jsonl and data/external. Usage, from the repo root of a git checkout of exp/spark:
#   setsid nohup bash experiments/results/E14/spark/run_e14_base.sh > runs/e14_base.log 2>&1 < /dev/null &
cd "$(git rev-parse --show-toplevel)" || exit 1
host=$([ "$(hostname)" = peanut2 ] && echo PEANUT2 || echo PEANUT)
R=experiments/results/E14/spark
( export PATH=$HOME/micromamba/envs/vllm/bin:/usr/local/cuda/bin:$PATH CUDA_HOME=/usr/local/cuda OMP_NUM_THREADS=4
  setsid nohup ~/.local/bin/gpu-solo vllm serve Qwen/Qwen3-4B --port 8000 --gpu-memory-utilization 0.3 \
    --max-model-len 16384 > runs/vllm_qwen_e14.log 2>&1 < /dev/null & )
for i in $(seq 60); do curl -s -m 3 localhost:8000/v1/models > /dev/null && break; sleep 10; done

OMP_NUM_THREADS=4 ~/micromamba/envs/gpu-lab/bin/python -u -m decomp_data.cli evaluate --config $R/configs/eval_base_qwen3_4b.yaml
rc=$?
pkill -f "vllm serve Qwen/Qwen3-4B"
echo "[run_e14_base] evaluate rc=$rc; vLLM server stopped"

mkdir -p $R/base_qwen3_4b
cp runs/eval_base_qwen3_4b/reports/eval_qwen3_4b.json runs/eval_base_qwen3_4b/reports/eval_qwen3_4b.md $R/base_qwen3_4b/ 2>/dev/null
grep -E '^\[evaluate' runs/e14_base.log > $R/base_qwen3_4b/run.log
status=$([ $rc -eq 0 ] && echo "done" || echo "stopped with rc=$rc")
git add $R/base_qwen3_4b
git commit -q -m "E14: base Qwen3-4B on the pilot's test and test_ood, 3 seeds, with external benchmarks ($status, committed by run_e14_base.sh on $host)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- $R/base_qwen3_4b
for i in 1 2 3 4; do
  git pull -q --no-rebase --no-edit origin exp/spark && git push -q origin exp/spark && break
  sleep $((2 ** i * 5))
done
echo "[run_e14_base] committed and pushed"
