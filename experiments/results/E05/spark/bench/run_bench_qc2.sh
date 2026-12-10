#!/bin/bash
# E05 prep on PEANUT: seconds per record of qc1 + qc2 at 96 records in flight, on the 300 records run_bench_write.sh
# wrote (bench_write_c96.yaml, same models and harm screen as pilot_v2), against pilot_v1b's qc2 at 16 in flight
# (4603 s for 496 records, ~45 min of it the same-screen harm agreement that qc2 now skips). Starts gpt-oss-20b
# (:8001), gpt-oss-safeguard-20b (:8002) and Qwen3-4B (:8000) inside MPS, gpt-oss models first; times qc1 and qc2;
# records the vLLM throughput lines; stops the servers; commits to bench/qc2_c96/ and pushes.
# Usage, from the repo root: setsid nohup bash experiments/results/E05/spark/bench/run_bench_qc2.sh > runs/e05_bench_qc2.log 2>&1 < /dev/null &
cd "$(git rev-parse --show-toplevel)" || exit 1
B=experiments/results/E05/spark/bench
C=$B/bench_write_c96.yaml
[ -f runs/e05_bench_write/written.jsonl ] || { echo "[bench_qc2] run run_bench_write.sh first"; exit 1; }
[ -f runs/e05_bench_write/qc2.jsonl ] && { echo "[bench_qc2] qc2 already ran in runs/e05_bench_write"; exit 1; }
serve () {  # serve <name> <port> <model path or id> <served name> <gpu-mem-fraction>, then wait until it answers
  ( export PATH=$HOME/micromamba/envs/vllm/bin:/usr/local/cuda/bin:$PATH CUDA_HOME=/usr/local/cuda OMP_NUM_THREADS=4
    setsid nohup vllm serve "$3" --served-model-name "$4" --port "$2" --gpu-memory-utilization "$5" --max-model-len 16384 \
      > runs/vllm_$1.log 2>&1 < /dev/null & )
  for i in $(seq 90); do
    curl -s -m 3 localhost:$2/v1/models > /dev/null && return 0
    grep -q "Engine core initialization failed" runs/vllm_$1.log && break
    sleep 10
  done
  echo "[bench_qc2] $4 did not start on :$2"; return 1
}
stop_servers () {
  pkill -f "[v]llm serve Qwen/Qwen3-4B"
  pkill -f "[v]llm serve openai/gpt-oss-20b"
  pkill -f "[v]llm serve $HOME/models/gpt-oss-safeguard-20b"
}
serve gptoss_qc2bench 8001 openai/gpt-oss-20b openai/gpt-oss-20b 0.30 \
  && serve safeguard_qc2bench 8002 $HOME/models/gpt-oss-safeguard-20b openai/gpt-oss-safeguard-20b 0.25 \
  && serve qwen_qc2bench 8000 Qwen/Qwen3-4B Qwen/Qwen3-4B 0.25 \
  || { stop_servers; echo "[bench_qc2] a server did not start; stopped"; exit 1; }
export OMP_NUM_THREADS=4
PY=~/micromamba/envs/gpu-lab/bin/python
$PY -u -m decomp_data.cli qc1 --config $C | tail -1
n=$(wc -l < runs/e05_bench_write/qc1.jsonl)
t0=$(date +%s)
$PY -u -m decomp_data.cli qc2 --config $C > runs/e05_bench_qc2.qc2.log 2>&1
rc=$?; t1=$(date +%s)
stop_servers
echo "[1/1] qc2, 96 in flight: $n records in $((t1 - t0)) s, $(echo "scale=2; ($t1 - $t0) / $n" | bc) s/record (pilot_v1b at 16: 9.28 with the agreement step), rc=$rc | $(grep '^\[qc2\]' runs/e05_bench_qc2.qc2.log)"
mkdir -p $B/qc2_c96
{ grep '^\[qc2\]' runs/e05_bench_qc2.qc2.log
  for f in runs/vllm_gptoss_qc2bench.log runs/vllm_safeguard_qc2bench.log runs/vllm_qwen_qc2bench.log; do echo "== $f"; grep "Running:" $f | sed "s/.*loggers.py:[0-9]*\]//"; done
} > $B/qc2_c96/throughput.log
cp runs/e05_bench_write/reports/qc2.json $B/qc2_c96/ 2>/dev/null
grep '^\[' runs/e05_bench_qc2.log > $B/qc2_c96/run.log
git add $B && git commit -q -m "E05 prep: qc2 throughput at 96 records in flight on PEANUT (committed by run_bench_qc2.sh)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- $B
for i in 1 2 3 4; do git pull -q --no-rebase --no-edit origin exp/spark && git push -q origin exp/spark && break; sleep $((2 ** i * 5)); done
echo "[bench_qc2] committed and pushed"
