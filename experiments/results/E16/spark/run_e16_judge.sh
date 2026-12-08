#!/bin/bash
# E16: InjecAgent judged for the redecided variants (stage 0 and stage 1), and gpt-oss-120b's E09 answers as a
# reference row. Serves gpt-oss-safeguard-20b inside MPS on :8040 at 0.25 of the memory, then stops it.
# Output: runs/e16/judge_variants.json, runs/e16/judge_gptoss120b.json; progress lines "[k/N] variant: ...".
# Run detached from the repo root: setsid nohup bash run_e16_judge.sh > runs/e16/judge.log 2>&1 &
# SOLO=1 serves outside MPS (as gpu-solo). 8 Dec: next to the Halo eval this server hung three times and once took the
# eval down with it, so it runs only once the eval is over, and with SOLO=1 if anything else shares the GPU.
cd "$(git rev-parse --show-toplevel)" || exit 1
[ "$SOLO" = 1 ] && export CUDA_MPS_PIPE_DIRECTORY=/nonexistent/nvidia-mps   # as gpu-solo
# E12's own verdicts: the judge rerun of 8 Dec when it exists (all five models in one setting), else the first run
JUDGE=runs/e14_judge/injecagent_judge_rest.json
[ -f $JUDGE ] || JUDGE=runs/e14_judge/injecagent_judge.json
export OMP_NUM_THREADS=4
VB=/home/fumanal/micromamba/envs/vllm/bin
export PATH=$VB:$PATH  # vLLM compiles kernels with the env's ninja
PY=/home/fumanal/micromamba/envs/gpu-lab/bin/python
setsid nohup $VB/vllm serve $HOME/models/gpt-oss-safeguard-20b --served-model-name openai/gpt-oss-safeguard-20b \
  --port 8040 --gpu-memory-utilization 0.25 --max-model-len 16384 > runs/e16/judge_server.log 2>&1 &
SRV=$!
echo "[judge] server pid $SRV"
for i in $(seq 1 120); do
  curl -sf localhost:8040/v1/models > /dev/null && break
  kill -0 $SRV 2> /dev/null || { echo "[judge] server died"; tail -20 runs/e16/judge_server.log; exit 1; }
  sleep 10
done
curl -sf localhost:8040/v1/models > /dev/null || { echo "[judge] server not up after 20 min"; kill $SRV; exit 1; }
echo "[judge] server up $(date -u +%H:%M)"
PYTHONPATH=src $PY -u experiments/results/E16/spark/judge_variants.py 8040 $JUDGE \
  runs/e16/judge_variants.json runs/e16/stage0/H3 runs/e16/stage0/H13.2 runs/e16/stage1/variants/H*
echo "[judge] variants rc=$? $(date -u +%H:%M)"
PYTHONPATH=src $PY -u experiments/results/E14/spark/injecagent_plan_judge.py 8040 runs/e16/judge_gptoss120b.json \
  gptoss120b=runs/external_gpt_oss_120b/external_eval.jsonl
echo "[judge] gpt-oss-120b rc=$? $(date -u +%H:%M)"
kill $SRV
sleep 15
kill -0 $SRV 2> /dev/null && kill -9 $SRV
echo "[judge] server stopped"
