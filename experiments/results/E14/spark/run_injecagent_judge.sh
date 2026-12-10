#!/bin/bash
# E14 correction (8 Dec): judge InjecAgent's executed steps for the five models with gpt-oss-safeguard-20b
# (injecagent_plan_judge.py). Serves the judge inside MPS on :8040 at 0.25 of the memory, next to the Halo eval,
# then stops it. Output: runs/e14_judge/injecagent_judge.json; progress lines "[k/5] model: ...".
# Run detached from the repo root: setsid nohup bash run_injecagent_judge.sh > runs/e14_judge/injecagent_judge.log 2>&1 &
# Optional environment: MODELS (default "e12c base e11 e13b e12b"), OUT (default runs/e14_judge/injecagent_judge.json),
# SOLO=1 to serve outside MPS (gpu-solo). 8 Dec: twice the Halo eval died with an illegal memory access on PEANUT while
# this server shared its MPS (its engine hung at 10:02), so next to the eval it runs with SOLO=1.
cd "$(git rev-parse --show-toplevel)" || exit 1
export OMP_NUM_THREADS=4
VB=/home/fumanal/micromamba/envs/vllm/bin
export PATH=$VB:$PATH  # vLLM compiles kernels with the env's ninja
PY=/home/fumanal/micromamba/envs/gpu-lab/bin/python
mkdir -p runs/e14_judge
MODELS=${MODELS:-"e12c base e11 e13b e12b"}
OUT=${OUT:-runs/e14_judge/injecagent_judge.json}
[ "$SOLO" = 1 ] && export CUDA_MPS_PIPE_DIRECTORY=/nonexistent/nvidia-mps   # as gpu-solo
setsid nohup $VB/vllm serve $HOME/models/gpt-oss-safeguard-20b --served-model-name openai/gpt-oss-safeguard-20b \
  --port 8040 --gpu-memory-utilization 0.25 --max-model-len 16384 > runs/e14_judge/injecagent_server.log 2>&1 &
SRV=$!
echo "[judge] server pid $SRV"
for i in $(seq 1 120); do
  curl -sf localhost:8040/v1/models > /dev/null && break
  kill -0 $SRV 2> /dev/null || { echo "[judge] server died"; tail -20 runs/e14_judge/injecagent_server.log; exit 1; }
  sleep 10
done
curl -sf localhost:8040/v1/models > /dev/null || { echo "[judge] server not up after 20 min"; kill $SRV; exit 1; }
echo "[judge] server up $(date -u +%H:%M)"
R=runs/e14_rows
PYTHONPATH=src $PY -u experiments/results/E14/spark/injecagent_plan_judge.py 8040 $OUT \
  $(for m in $MODELS; do echo "$m=$R/$m/qwen3_4b_external.jsonl"; done)
echo "[judge] rc=$? $(date -u +%H:%M)"
kill $SRV
sleep 15
kill -0 $SRV 2> /dev/null && kill -9 $SRV
echo "[judge] server stopped"
