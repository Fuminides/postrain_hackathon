#!/bin/bash
# E02 pilot on PEANUT: runs pilot_spark.yaml stage by stage (run_stages.py, one [k/N] line per stage),
# then, whether it passed or not, copies QC_REPORT.md, reports/ and the stage logs here, commits and pushes
# them to exp/spark, and stops the two vLLM servers it used (Qwen3-4B, gpt-oss-20b).
# Usage (from the repo root): setsid nohup bash experiments/results/E02/spark/run_pilot.sh > runs/pilot_v1.log 2>&1 &
cd "$(git rev-parse --show-toplevel)" || exit 1
R=experiments/results/E02/spark
export OMP_NUM_THREADS=4
~/micromamba/envs/gpu-lab/bin/python -u $R/run_stages.py $R/pilot_spark.yaml runs/pilot_v1_logs
rc=$?

pkill -f "vllm serve Qwen/Qwen3-4B"
pkill -f "vllm serve openai/gpt-oss-20b"
echo "[run_pilot] stages rc=$rc; vLLM servers stopped"

mkdir -p $R/pilot/logs
cp runs/pilot_v1/QC_REPORT.md $R/pilot/ 2>/dev/null
cp -r runs/pilot_v1/reports $R/pilot/ 2>/dev/null
cp runs/pilot_v1_logs/*.log $R/pilot/logs/ 2>/dev/null
grep '^\[' runs/pilot_v1.log > $R/pilot/run.log
status=$([ $rc -eq 0 ] && echo "done" || echo "stopped with rc=$rc")
git add $R/pilot
git commit -q -m "E02: 500-record pilot on PEANUT ($status, committed by run_pilot.sh)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- $R/pilot
for i in 1 2 3 4; do git push origin exp/spark && break; sleep $((2 ** i * 5)); done
echo "[run_pilot] committed and pushed"
