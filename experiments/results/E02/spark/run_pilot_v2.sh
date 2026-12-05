#!/bin/bash
# pilot_v2 on PEANUT2: pilot_v1 re-run from qc2 with qc.min_sim 0.7 and the new harm screen, gpt-oss-safeguard-20b with
# harm_guard_v4 (pilot_v2_spark.yaml). Seeds runs/pilot_v2 with pilot_v1's skeletons, written and qc1 files and its
# write/qc1 rejections; starts Qwen3-4B (:8000), gpt-oss-20b (:8001) and gpt-oss-safeguard-20b (:8002, from
# ~/models/gpt-oss-safeguard-20b) inside MPS, one at a time, the two gpt-oss models first, and reuses a server that
# already answers on its port; if one does not start, stops them all and exits before any stage runs. (The first
# attempt, 5 Dec 13:45 UTC, started Qwen first; gpt-oss-20b then failed in CUDA graph capture with "an illegal
# instruction was encountered", the stages went on without it, and the Qwen server died when the MPS server reset.
# gpt-oss-20b alone in MPS started normally right after.) Then runs the stages from qc2 (run_stages.py, one [k/N] line
# per stage); stops the servers; copies QC_REPORT.md, reports/ and the stage logs to pilot_v2/, commits and pushes them.
# Usage, from the repo root: setsid nohup bash experiments/results/E02/spark/run_pilot_v2.sh > runs/pilot_v2.log 2>&1 < /dev/null &
cd "$(git rev-parse --show-toplevel)" || exit 1
R=experiments/results/E02/spark
B=$(git branch --show-current)
[ -e runs/pilot_v2 ] && { echo "[run_pilot_v2] runs/pilot_v2 exists, move it away first"; exit 1; }
mkdir -p runs/pilot_v2/reports
cp runs/pilot_v1/{skeletons,written,qc1}.jsonl runs/pilot_v2/
cp runs/pilot_v1/reports/{sample,template_splits,generator_sanity_DS-PR-14,qc1}.json runs/pilot_v2/reports/
~/micromamba/envs/gpu-lab/bin/python -c "
import json
rows = [l for l in open('runs/pilot_v1/rejected.jsonl') if json.loads(l).get('rejected_at') in ('write', 'qc1')]
open('runs/pilot_v2/rejected.jsonl', 'w').writelines(rows); print(f'[run_pilot_v2] seeded, {len(rows)} write/qc1 rejections')"

serve () {  # serve <name> <port> <model path or id> <served name> <gpu-mem-fraction>, then wait until it answers
  curl -s -m 3 localhost:$2/v1/models | grep -q "\"$4\"" && { echo "[run_pilot_v2] $4 already answers on :$2"; return 0; }
  ( export PATH=$HOME/micromamba/envs/vllm/bin:/usr/local/cuda/bin:$PATH CUDA_HOME=/usr/local/cuda OMP_NUM_THREADS=4
    setsid nohup vllm serve "$3" --served-model-name "$4" --port "$2" --gpu-memory-utilization "$5" --max-model-len 16384 \
      > runs/vllm_$1.log 2>&1 < /dev/null & )
  for i in $(seq 90); do
    curl -s -m 3 localhost:$2/v1/models > /dev/null && { echo "[run_pilot_v2] $4 up on :$2"; return 0; }
    grep -q "Engine core initialization failed" runs/vllm_$1.log && break
    sleep 10
  done
  echo "[run_pilot_v2] $4 did not start on :$2"; return 1
}
stop_servers () {
  pkill -f "[v]llm serve Qwen/Qwen3-4B"
  pkill -f "[v]llm serve openai/gpt-oss-20b"
  pkill -f "[v]llm serve $HOME/models/gpt-oss-safeguard-20b"
}
serve gptoss_v2 8001 openai/gpt-oss-20b openai/gpt-oss-20b 0.30 \
  && serve safeguard_v2 8002 $HOME/models/gpt-oss-safeguard-20b openai/gpt-oss-safeguard-20b 0.25 \
  && serve qwen_v2 8000 Qwen/Qwen3-4B Qwen/Qwen3-4B 0.25 \
  || { stop_servers; echo "[run_pilot_v2] a server did not start; servers stopped, no stage run"; exit 1; }
export OMP_NUM_THREADS=4
~/micromamba/envs/gpu-lab/bin/python -u $R/run_stages.py $R/pilot_v2_spark.yaml runs/pilot_v2_logs qc2
rc=$?

stop_servers
echo "[run_pilot_v2] stages rc=$rc; vLLM servers stopped"

mkdir -p $R/pilot_v2/logs
cp runs/pilot_v2/QC_REPORT.md $R/pilot_v2/ 2>/dev/null
cp -r runs/pilot_v2/reports $R/pilot_v2/ 2>/dev/null
cp runs/pilot_v2_logs/*.log $R/pilot_v2/logs/ 2>/dev/null
grep '^\[' runs/pilot_v2.log > $R/pilot_v2/run.log
status=$([ $rc -eq 0 ] && echo "done" || echo "stopped with rc=$rc")
git add $R/pilot_v2
git commit -q -m "E02: pilot_v2, the pilot re-run from qc2 with qc.min_sim 0.7 and gpt-oss-safeguard-20b with harm_guard_v4 on PEANUT2 ($status, committed by run_pilot_v2.sh)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- $R/pilot_v2
for i in 1 2 3 4; do
  git pull -q --no-rebase --no-edit origin $B && git push -q origin $B && break
  sleep $((2 ** i * 5))
done
echo "[run_pilot_v2] committed and pushed to $B"
