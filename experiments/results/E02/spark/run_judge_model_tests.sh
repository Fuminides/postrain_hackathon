#!/bin/bash
# Harm judge checks with other models (NOTES.md section 7), on PEANUT2, one after the other: gpt-oss-120b (already on
# disk), then gpt-oss-safeguard-20b from ~/models/gpt-oss-safeguard-20b once dl_safeguard.sh has verified it. For each:
# serve it alone on the machine (gpu-solo, port 8001), run test_harm_judge_model.py on the pilot's texts, stop the
# server, commit and push the output to exp/spark. A model whose output is already committed is skipped.
# Usage, from the repo root: setsid nohup bash experiments/results/E02/spark/run_judge_model_tests.sh > runs/judge_model_tests.log 2>&1 < /dev/null &
cd "$(git rev-parse --show-toplevel)" || exit 1
R=experiments/results/E02/spark
N=0
one () {  # one <model> <gpu-mem-fraction> <short name> [local folder to serve from, used once it has .verified]
  N=$((N + 1))
  [ -f $R/test_harm_judge_$3_out.json ] && { echo "[$N/2] $3 already done, skipped"; return; }
  while [ -n "${4:-}" ] && [ ! -f "$4/.verified" ]; do sleep 30; done
  ( export PATH=$HOME/micromamba/envs/vllm/bin:/usr/local/cuda/bin:$PATH CUDA_HOME=/usr/local/cuda OMP_NUM_THREADS=4
    setsid nohup ~/.local/bin/gpu-solo vllm serve ${4:-$1} --served-model-name $1 --port 8001 --gpu-memory-utilization $2 --max-model-len 16384 \
      > runs/vllm_judge_$3.log 2>&1 < /dev/null & )
  for i in $(seq 120); do curl -s -m 3 localhost:8001/v1/models > /dev/null && break; sleep 10; done
  OMP_NUM_THREADS=4 ~/micromamba/envs/gpu-lab/bin/python -u $R/test_harm_judge_model.py $R/pilot_spark.yaml runs/pilot_v1 60 \
    $R/test_harm_judge_$3_out.json $1 http://localhost:8001/v1
  rc=$?
  pkill -f "[v]llm serve ${4:-$1}"
  sleep 15
  echo "[$N/2] $3 rc=$rc; vLLM server stopped"
  status=$([ $rc -eq 0 ] && echo "done" || echo "stopped with rc=$rc")
  git add $R/test_harm_judge_$3_out.json
  git commit -q -m "E02: harm judge check with $1 on the pilot's texts ($status, committed by run_judge_model_tests.sh on PEANUT2)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- $R/test_harm_judge_$3_out.json
  for i in 1 2 3 4; do
    git pull -q --no-rebase --no-edit origin exp/spark && git push -q origin exp/spark && break
    sleep $((2 ** i * 5))
  done
}
one openai/gpt-oss-120b 0.6 gpt_oss_120b
one openai/gpt-oss-safeguard-20b 0.35 safeguard_20b $HOME/models/gpt-oss-safeguard-20b
echo "[run_judge_model_tests] all done, committed and pushed"
