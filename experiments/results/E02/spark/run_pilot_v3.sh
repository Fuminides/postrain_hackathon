#!/bin/bash
# pilot_v3 on one Spark, after the fixes for the pilot_v2 audit (pilot_v3_spark.yaml): starts gpt-oss-20b (:8001),
# gpt-oss-safeguard-20b (:8002) and Qwen3-4B (:8000) inside MPS, the two gpt-oss models first, reusing a server that
# already answers; then every stage from sanity (run_stages.py, one [k/N] line per stage); stops the servers; copies
# QC_REPORT.md, reports/, the audit sheet and the stage logs to pilot_v3/; commits and pushes them.
# Usage, from the repo root: setsid nohup bash experiments/results/E02/spark/run_pilot_v3.sh > runs/pilot_v3.log 2>&1 < /dev/null &
cd "$(git rev-parse --show-toplevel)" || exit 1
R=experiments/results/E02/spark
B=$(git branch --show-current)
[ -e runs/pilot_v3 ] && { echo "[run_pilot_v3] runs/pilot_v3 exists, move it away first"; exit 1; }
export HF_HUB_OFFLINE=1  # every model is in the local cache; PEANUT2's eduroam DNS fails at times
serve () {  # serve <name> <port> <model path or id> <served name> <gpu-mem-fraction>, then wait until it answers
  curl -s -m 3 localhost:$2/v1/models | grep -q "\"$4\"" && { echo "[run_pilot_v3] $4 already answers on :$2"; return 0; }
  ( export PATH=$HOME/micromamba/envs/vllm/bin:/usr/local/cuda/bin:$PATH CUDA_HOME=/usr/local/cuda OMP_NUM_THREADS=4
    setsid nohup vllm serve "$3" --served-model-name "$4" --port "$2" --gpu-memory-utilization "$5" --max-model-len 16384 \
      > runs/vllm_$1.log 2>&1 < /dev/null & )
  for i in $(seq 90); do
    curl -s -m 3 localhost:$2/v1/models > /dev/null && { echo "[run_pilot_v3] $4 up on :$2"; return 0; }
    grep -q "Engine core initialization failed" runs/vllm_$1.log && break
    sleep 10
  done
  echo "[run_pilot_v3] $4 did not start on :$2"; return 1
}
stop_servers () {
  pkill -f "[v]llm serve Qwen/Qwen3-4B"
  pkill -f "[v]llm serve openai/gpt-oss-20b"
  pkill -f "[v]llm serve $HOME/models/gpt-oss-safeguard-20b"
}
serve gptoss_v3 8001 openai/gpt-oss-20b openai/gpt-oss-20b 0.30 \
  && serve safeguard_v3 8002 $HOME/models/gpt-oss-safeguard-20b openai/gpt-oss-safeguard-20b 0.25 \
  && serve qwen_v3 8000 Qwen/Qwen3-4B Qwen/Qwen3-4B 0.25 \
  || { stop_servers; echo "[run_pilot_v3] a server did not start; servers stopped, no stage run"; exit 1; }
export OMP_NUM_THREADS=4
~/micromamba/envs/gpu-lab/bin/python -u $R/run_stages.py $R/pilot_v3_spark.yaml runs/pilot_v3_logs
rc=$?

stop_servers
echo "[run_pilot_v3] stages rc=$rc; vLLM servers stopped"

mkdir -p $R/pilot_v3/logs $R/pilot_v3/audit
cp runs/pilot_v3/QC_REPORT.md $R/pilot_v3/ 2>/dev/null
cp -r runs/pilot_v3/reports $R/pilot_v3/ 2>/dev/null
cp runs/pilot_v3/audit/* $R/pilot_v3/audit/ 2>/dev/null
cp runs/pilot_v3_logs/*.log $R/pilot_v3/logs/ 2>/dev/null
grep '^\[' runs/pilot_v3.log > $R/pilot_v3/run.log
status=$([ $rc -eq 0 ] && echo "done" || echo "stopped with rc=$rc")
git add $R/pilot_v3
git commit -q -m "E02: pilot_v3, the pilot after the fixes for the pilot_v2 audit, on $(hostname) ($status, committed by run_pilot_v3.sh)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- $R/pilot_v3
for i in 1 2 3 4; do
  git pull -q --no-rebase --no-edit origin $B && git push -q origin $B && break
  sleep $((2 ** i * 5))
done
echo "[run_pilot_v3] committed and pushed to $B"
