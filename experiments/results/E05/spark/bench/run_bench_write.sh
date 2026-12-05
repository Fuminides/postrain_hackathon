#!/bin/bash
# E05 prep on PEANUT: seconds per record of the write stage at 96 records in flight (bench_write_c96.yaml), against
# pilot_v1's 2.09 s/record at 32 (1046 s for 500). Waits for run_pilot_v1b.sh to end, starts Qwen3-4B (:8000) and
# gpt-oss-20b (:8001) inside MPS as in the pilot, samples 300 new skeletons, times `write`, records the vLLM
# throughput lines, stops the servers, commits the log to bench/ and pushes.
# Usage, from the repo root: setsid nohup bash experiments/results/E05/spark/bench/run_bench_write.sh > runs/e05_bench_write.log 2>&1 < /dev/null &
cd "$(git rev-parse --show-toplevel)" || exit 1
B=experiments/results/E05/spark/bench
C=$B/bench_write_c96.yaml
while pgrep -f "bash experiments/results/E02/spark/[r]un_pilot_v1b.sh" > /dev/null; do sleep 30; done
[ -e runs/e05_bench_write ] && { echo "[bench_write] runs/e05_bench_write exists"; exit 1; }
serve () {  # serve <name> <port> <model> <gpu-mem-fraction>, then wait until it answers
  ( export PATH=$HOME/micromamba/envs/vllm/bin:/usr/local/cuda/bin:$PATH CUDA_HOME=/usr/local/cuda OMP_NUM_THREADS=4
    setsid nohup vllm serve "$3" --port "$2" --gpu-memory-utilization "$4" --max-model-len 16384 > runs/vllm_$1.log 2>&1 < /dev/null & )
  for i in $(seq 90); do
    curl -s -m 3 localhost:$2/v1/models > /dev/null && return 0
    grep -q "Engine core initialization failed" runs/vllm_$1.log && break
    sleep 10
  done
  echo "[bench_write] $3 did not start on :$2"; return 1
}
stop_servers () { pkill -f "[v]llm serve Qwen/Qwen3-4B"; pkill -f "[v]llm serve openai/gpt-oss-20b"; }
serve gptoss_bench 8001 openai/gpt-oss-20b 0.35 && serve qwen_bench 8000 Qwen/Qwen3-4B 0.25 \
  || { stop_servers; echo "[bench_write] a server did not start; stopped"; exit 1; }
export OMP_NUM_THREADS=4
PY=~/micromamba/envs/gpu-lab/bin/python
$PY -u -m decomp_data.cli sample --config $C | tail -1
t0=$(date +%s)
$PY -u -m decomp_data.cli write --config $C > runs/e05_bench_write.write.log 2>&1
rc=$?; t1=$(date +%s)
stop_servers
n=$(wc -l < runs/e05_bench_write/written.jsonl)
echo "[1/1] write, 96 in flight: $n of 300 written in $((t1 - t0)) s, $(echo "scale=2; ($t1 - $t0) / 300" | bc) s/record (pilot_v1 at 32: 2.09), rc=$rc"
mkdir -p $B/write_c96
{ grep '^\[write\]' runs/e05_bench_write.write.log
  for f in runs/vllm_gptoss_bench.log runs/vllm_qwen_bench.log; do echo "== $f"; grep "Running:" $f | sed "s/.*loggers.py:[0-9]*\]//"; done
} > $B/write_c96/throughput.log
grep '^\[' runs/e05_bench_write.log > $B/write_c96/run.log
git add $B && git commit -q -m "E05 prep: write-stage throughput at 96 records in flight on PEANUT (committed by run_bench_write.sh)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- $B
for i in 1 2 3 4; do git pull -q --no-rebase --no-edit origin exp/spark && git push -q origin exp/spark && break; sleep $((2 ** i * 5)); done
echo "[bench_write] committed and pushed"
