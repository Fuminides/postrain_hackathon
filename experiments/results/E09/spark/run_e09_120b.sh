#!/bin/bash
# E09 row for gpt-oss-120b on PEANUT: copy the model from PEANUT2 (peer-get) if missing, serve it alone on the machine
# (gpu-solo, port 8003), run run_e09.sh gpt_oss_120b (smoke, then the full set), stop the server, copy the report
# here as gpt_oss_120b.json, then commit and push it to exp/spark.
# Usage, from the repo root: setsid nohup bash experiments/results/E09/spark/run_e09_120b.sh > runs/E09_gpt_oss_120b.log 2>&1 < /dev/null &
cd "$(git rev-parse --show-toplevel)" || exit 1
R=experiments/results/E09/spark
M=openai/gpt-oss-120b
~/.local/bin/peer-get $HOME/.cache/huggingface/hub/models--openai--gpt-oss-120b
( export PATH=$HOME/micromamba/envs/vllm/bin:/usr/local/cuda/bin:$PATH CUDA_HOME=/usr/local/cuda OMP_NUM_THREADS=4
  setsid nohup ~/.local/bin/gpu-solo vllm serve $M --port 8003 --gpu-memory-utilization 0.6 --max-model-len 16384 \
    > runs/vllm_gptoss120.log 2>&1 < /dev/null & )
for i in $(seq 120); do curl -s -m 3 localhost:8003/v1/models > /dev/null && break; sleep 10; done

bash $R/run_e09.sh gpt_oss_120b
rc=$?
pkill -f "[v]llm serve $M"
echo "[run_e09_120b] rc=$rc; vLLM server stopped"

cp runs/external_gpt_oss_120b/reports/external_DS-EX.json $R/gpt_oss_120b.json 2>/dev/null
status=$([ $rc -eq 0 ] && echo "done" || echo "stopped with rc=$rc")
git add $R/gpt_oss_120b.json
git commit -q -m "E09: external evaluation of gpt-oss-120b on PEANUT ($status, committed by run_e09_120b.sh)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- $R/gpt_oss_120b.json
for i in 1 2 3 4; do
  git pull -q --no-rebase --no-edit origin exp/spark && git push -q origin exp/spark && break
  sleep $((2 ** i * 5))
done
echo "[run_e09_120b] committed and pushed"
