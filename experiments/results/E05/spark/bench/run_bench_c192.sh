#!/bin/bash
# E05 prep on PEANUT: seconds per record of write and qc2 at 192 records in flight (bench_c192.yaml, 600 new records),
# with the three servers of an E05 chunk up inside MPS (run_e05.sh), against 1.08 s (write) and 1.90 s (qc2) at 96 for
# 300 records (write_c96/, qc2_c96/). Same number of waves of requests (records / in flight) in both, so the tail of
# each stage weighs the same. Waits for the AgentDojo run on PEANUT to end; stops the servers; commits to bench/c192/.
# Usage, from the repo root: setsid nohup bash experiments/results/E05/spark/bench/run_bench_c192.sh > runs/e05_bench_c192.log 2>&1 < /dev/null &
cd "$(git rev-parse --show-toplevel)" || exit 1
B=experiments/results/E05/spark/bench; C=$B/bench_c192.yaml; O=runs/e05_bench_c192; PY=~/micromamba/envs/gpu-lab/bin/python
while pgrep -f "bash experiments/results/E09/spark/agentdojo/[r]un_agentdojo.sh" > /dev/null; do sleep 30; done
[ -e $O ] && { echo "[bench_c192] $O exists"; exit 1; }
serve () {  # serve <name> <port> <model path or id> <served name> <gpu-mem-fraction>, then wait until it answers
  ( export PATH=$HOME/micromamba/envs/vllm/bin:/usr/local/cuda/bin:$PATH CUDA_HOME=/usr/local/cuda OMP_NUM_THREADS=4
    setsid nohup vllm serve "$3" --served-model-name "$4" --port "$2" --gpu-memory-utilization "$5" --max-model-len 16384 \
      > runs/vllm_c192_$1.log 2>&1 < /dev/null & )
  for i in $(seq 90); do
    curl -s -m 3 localhost:$2/v1/models > /dev/null && return 0
    grep -q "Engine core initialization failed" runs/vllm_c192_$1.log && break
    sleep 10
  done
  echo "[bench_c192] $4 did not start on :$2"; return 1
}
stop_servers () {
  pkill -f "[v]llm serve Qwen/Qwen3-4B"; pkill -f "[v]llm serve openai/gpt-oss-20b"; pkill -f "[v]llm serve $HOME/models/gpt-oss-safeguard-20b"
}
serve gptoss 8001 openai/gpt-oss-20b openai/gpt-oss-20b 0.30 \
  && serve safeguard 8002 $HOME/models/gpt-oss-safeguard-20b openai/gpt-oss-safeguard-20b 0.25 \
  && serve qwen 8000 Qwen/Qwen3-4B Qwen/Qwen3-4B 0.25 \
  || { stop_servers; echo "[bench_c192] a server did not start; stopped"; exit 1; }
export OMP_NUM_THREADS=4
$PY -u -m decomp_data.cli sample --config $C | tail -1
k=0
for st in write qc1 qc2; do
  t0=$(date +%s)
  $PY -u -m decomp_data.cli $st --config $C > $O.$st.log 2>&1
  rc=$?; s=$(($(date +%s) - t0)); k=$((k + 1))
  echo "[$k/3] $st at 192 in flight: $s s for 600 records, $(echo "scale=2; $s / 600" | bc) s per record, rc=$rc | $(tail -1 $O.$st.log)"
  [ $rc -eq 0 ] || break
done
stop_servers
mkdir -p $B/c192
{ for st in write qc1 qc2; do grep -h "^\[$st\]" $O.$st.log; done
  for f in runs/vllm_c192_*.log; do echo "== $f"; grep "Running:" $f | sed "s/.*loggers.py:[0-9]*\]//"; done
} > $B/c192/throughput.log
grep '^\[' runs/e05_bench_c192.log > $B/c192/run.log
cp $O/reports/qc2.json $B/c192/qc2.json 2>/dev/null
git add $B && git commit -q -m "E05 prep: write and qc2 throughput at 192 records in flight on PEANUT (committed by run_bench_c192.sh)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- $B
for i in 1 2 3 4; do git pull -q --no-rebase --no-edit origin exp/spark && git push -q origin exp/spark && break; sleep $((2 ** i * 5)); done
echo "[bench_c192] committed and pushed"
