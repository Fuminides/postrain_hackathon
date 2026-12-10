#!/bin/bash
# E12 cloud smoke (H018), trainer job: Halo's training image, async GRPO with environments through
# scripts/halo/train_grpo_decision.py (registers `decomp_decision`), one trainer rank, the rollout server at the
# network alias "vllm". Inputs and outputs on the private bucket mounted at /outputs.
set -u
IN=${IN:-/outputs/h018/inputs}
CFG=${CFG:-$IN/cfg/grpo-smoke-qwen3-4b.yaml}
DONE=${DONE:-/outputs/h018/grpo_done}
OUT=${OUT:-/outputs/h018/grpo}
URL="http://${HF_NETWORK_GROUP_PREFIX:-}vllm:8000"
date -u +start=%FT%T
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
echo "prefix=${HF_NETWORK_GROUP_PREFIX:-} host=$(hostname) server=$URL"
python - "$URL/health" <<'EOF'
import sys, time, urllib.request
url, t0 = sys.argv[1], time.time()
while True:
    try:
        urllib.request.urlopen(url, timeout=5)
        print(f"rollout server up after {time.time() - t0:.0f} s", flush=True)
        break
    except Exception as e:
        if time.time() - t0 > 1800:
            sys.exit(f"rollout server not up after 30 min: {e}")
        time.sleep(10)
EOF
[ $? -eq 0 ] || { touch "$DONE"; exit 3; }
date -u +server_up=%FT%T
nvidia-smi --query-gpu=timestamp,memory.used --format=csv,noheader,nounits -lms 2000 > /tmp/vram.csv &
VP=$!
cd /workspace
export PYTHONPATH=$IN/repo/src:/workspace PYTHONDONTWRITEBYTECODE=1
export DIST_NCCL_TIMEOUT_MINUTES=60 NCCL_IB_DISABLE=1 NCCL_NET=Socket NCCL_DEBUG=WARN
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
torchrun --nproc_per_node=1 $IN/repo/scripts/halo/train_grpo_decision.py "$CFG" --rollout_server_url="$URL" --output_dir="$OUT"
rc=$?
kill $VP
echo "peak_vram_mib=$(cut -d, -f2 /tmp/vram.csv | sort -n | tail -1)"
mkdir -p "$OUT" && cp /tmp/vram.csv "$OUT/vram_trainer.csv"
touch "$DONE"
date -u +end=%FT%T
exit $rc
