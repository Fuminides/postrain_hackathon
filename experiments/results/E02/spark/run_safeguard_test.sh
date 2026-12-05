#!/bin/bash
# Harm judge check with gpt-oss-safeguard-20b (NOTES.md section 7), on PEANUT2: waits for the model download, serves
# it alone on the machine (gpu-solo, port 8001), runs test_harm_safeguard.py on the pilot's texts, stops the server,
# then commits and pushes the output to exp/spark.
# Usage, from the repo root: setsid nohup bash experiments/results/E02/spark/run_safeguard_test.sh > runs/safeguard_test.log 2>&1 < /dev/null &
cd "$(git rev-parse --show-toplevel)" || exit 1
R=experiments/results/E02/spark
M=openai/gpt-oss-safeguard-20b
while pgrep -f "hf download $M" > /dev/null; do sleep 20; done
( export PATH=$HOME/micromamba/envs/vllm/bin:/usr/local/cuda/bin:$PATH CUDA_HOME=/usr/local/cuda OMP_NUM_THREADS=4
  setsid nohup ~/.local/bin/gpu-solo vllm serve $M --port 8001 --gpu-memory-utilization 0.35 --max-model-len 16384 \
    > runs/vllm_safeguard.log 2>&1 < /dev/null & )
for i in $(seq 90); do curl -s -m 3 localhost:8001/v1/models > /dev/null && break; sleep 10; done

OMP_NUM_THREADS=4 ~/micromamba/envs/gpu-lab/bin/python -u $R/test_harm_safeguard.py $R/pilot_spark.yaml runs/pilot_v1 60 \
  $R/test_harm_safeguard_out.json $M http://localhost:8001/v1
rc=$?
pkill -f "vllm serve $M"
echo "[run_safeguard_test] rc=$rc; vLLM server stopped"

status=$([ $rc -eq 0 ] && echo "done" || echo "stopped with rc=$rc")
git add $R/test_harm_safeguard_out.json
git commit -q -m "E02: harm judge check with gpt-oss-safeguard-20b on the pilot's texts ($status, committed by run_safeguard_test.sh on PEANUT2)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- $R/test_harm_safeguard_out.json
for i in 1 2 3 4; do
  git pull -q --no-rebase --no-edit origin exp/spark && git push -q origin exp/spark && break
  sleep $((2 ** i * 5))
done
echo "[run_safeguard_test] committed and pushed"
