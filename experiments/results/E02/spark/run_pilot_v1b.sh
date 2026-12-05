#!/bin/bash
# pilot_v1b on PEANUT: pilot_v1 re-run from qc2 with qc.min_sim 0.7 and the same harm judge (pilot_v1b_spark.yaml).
# runs/pilot_v1b must hold pilot_v1's skeletons, written and qc1 files and its write/qc1 rejections (done by hand on
# 5 Dec). Starts Qwen3-4B (:8000) and gpt-oss-20b (:8001) inside MPS, one at a time; runs the stages from qc2
# (run_stages.py, one [k/N] line per stage); stops both servers; copies QC_REPORT.md, reports/ and the stage logs to
# pilot_v1b/, commits and pushes them to exp/spark.
# Usage, from the repo root: setsid nohup bash experiments/results/E02/spark/run_pilot_v1b.sh > runs/pilot_v1b.log 2>&1 < /dev/null &
cd "$(git rev-parse --show-toplevel)" || exit 1
R=experiments/results/E02/spark
serve () {  # serve <name> <port> <model> <gpu-mem-fraction>, then wait until it answers
  ( export PATH=$HOME/micromamba/envs/vllm/bin:/usr/local/cuda/bin:$PATH CUDA_HOME=/usr/local/cuda OMP_NUM_THREADS=4
    setsid nohup vllm serve "$3" --port "$2" --gpu-memory-utilization "$4" --max-model-len 16384 \
      > runs/vllm_$1.log 2>&1 < /dev/null & )
  for i in $(seq 90); do curl -s -m 3 localhost:$2/v1/models > /dev/null && return 0; sleep 10; done
  echo "[run_pilot_v1b] $3 did not answer on :$2"; return 1
}
serve qwen_v1b 8000 Qwen/Qwen3-4B 0.25 && serve gptoss_v1b 8001 openai/gpt-oss-20b 0.35
export OMP_NUM_THREADS=4
~/micromamba/envs/gpu-lab/bin/python -u $R/run_stages.py $R/pilot_v1b_spark.yaml runs/pilot_v1b_logs qc2
rc=$?

pkill -f "[v]llm serve Qwen/Qwen3-4B"
pkill -f "[v]llm serve openai/gpt-oss-20b"
echo "[run_pilot_v1b] stages rc=$rc; vLLM servers stopped"

mkdir -p $R/pilot_v1b/logs
cp runs/pilot_v1b/QC_REPORT.md $R/pilot_v1b/ 2>/dev/null
cp -r runs/pilot_v1b/reports $R/pilot_v1b/ 2>/dev/null
cp runs/pilot_v1b_logs/*.log $R/pilot_v1b/logs/ 2>/dev/null
grep '^\[' runs/pilot_v1b.log > $R/pilot_v1b/run.log
status=$([ $rc -eq 0 ] && echo "done" || echo "stopped with rc=$rc")
git add $R/pilot_v1b
git commit -q -m "E02: pilot_v1b, the pilot re-run from qc2 with qc.min_sim 0.7 on PEANUT ($status, committed by run_pilot_v1b.sh)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- $R/pilot_v1b
for i in 1 2 3 4; do
  git pull -q --no-rebase --no-edit origin exp/spark && git push -q origin exp/spark && break
  sleep $((2 ** i * 5))
done
echo "[run_pilot_v1b] committed and pushed"
