#!/bin/bash
# E11 rehearsal H020, launched with nohup from runs/e11_rehearsal_h020. Two Halo LoRA SFTs of Qwen3-0.6B, 3 epochs each,
# every epoch kept (save_total_limit 3), default targets:
#   C, C2 oversampled: sft-rehearsal-e05p3-c2x3.yaml (E05 c00-c02, C2 stop and partial train records x3, 1,640 lines);
#   D, more data:      sft-rehearsal-e05p8.yaml (e05_partial_8, 3,674 train).
# Then decomp_data.eval_policy --no-thinking in the Halo image on H015's grpo_test and grpo_test_ood
# (runs/e05_partial_3/grpo), seeds 0-2, 4096 new tokens, batch 8, for each epoch checkpoint.
# Order, so that C is ready first and epochs 1 and 3 before epoch 2 (the deadline is ~19:30 UTC):
#   SFT C; C epochs 3 and 1; SFT D; D epochs 3 and 1; C epoch 2; D epoch 2.
# One [k/38] line per finished unit. No 2048-token fallback (H015's never triggered; a rerun would miss the deadline):
# a seed over 60 min is only flagged in its line.
set -u
REPO=/home/javier/Documentos/GitHub/postrain_hackathon
RUN=$REPO/runs/e11_rehearsal_h020
RES=$REPO/experiments/results/E11/burrita
IMG=halo:blackwell-1.3.0
N=38
k=0
cd $RUN
peak() { cut -d, -f2 "$1" | sort -n | tail -1; }
vram() { nvidia-smi --query-gpu=timestamp,memory.used --format=csv,noheader,nounits -lms 500 > "$1" & echo $!; }
declare -A CK

sft() {  # $1 = c|d
  local name=e05p3-c2x3; [ $1 = d ] && name=e05p8
  k=$((k+1)); local VP=$(vram vram_sft_$1.csv); local t0=$(date +%s)
  ~/.venv-halo/bin/whitehalo launch sft $RES/sft-rehearsal-$name.yaml -n 1 --format text --scratch none \
    --mount $REPO/runs/e10a_smoke/models:$REPO/runs/e10a_smoke/models:ro \
    --mount $REPO/runs/e10b_smoke/data:$REPO/runs/e10b_smoke/data:ro \
    --env HF_HUB_OFFLINE=1 --env HF_HUB_DISABLE_XET=1 > sft_$1.log 2>&1
  local rc=$?; kill $VP
  echo "[$k/$N] sft_$1 rc=$rc secs=$(( $(date +%s) - t0 )) peak_vram_mib=$(peak vram_sft_$1.csv)"
  docker run --rm -v $RUN:/w --entrypoint chown $IMG -R 1000:1000 /w/checkpoints
  local cks=($(ls -d checkpoints/sft-rehearsal-$name/checkpoint-* 2>/dev/null | awk -F- '{print $NF, $0}' | sort -n | cut -d" " -f2))
  local e=0
  for c in "${cks[@]}"; do
    e=$((e+1)); [ -f $c/adapter_config.json ] && CK[$1$e]=$c && echo "adapter $1 epoch $e: $RUN/$c"
  done
  [ ${#cks[@]} -eq 3 ] || echo "sft_$1: ${#cks[@]} checkpoints instead of 3"
}

evals() {  # $1 = c|d, $2 = epoch
  local ad=${CK[$1$2]:-}
  if [ -z "$ad" ]; then echo "no adapter for $1 epoch $2: skipped"; k=$((k+6)); return; fi
  for split in test test_ood; do
    for s in 0 1 2; do
      k=$((k+1)); local out=eval_tok4096/${1}_ep$2/$split/seed$s; mkdir -p $out
      local VP=$(vram $out/vram.csv); local t0=$(date +%s)
      docker run --rm --gpus all --user 1000:1000 -e HOME=/tmp -e HF_HUB_OFFLINE=1 -e PYTHONPATH=/repo/src \
        -v $REPO:/repo:ro -v $REPO/runs/models:/models:ro -v $REPO/runs/e10a_smoke/models:/base:ro \
        -v $REPO/runs/e05_partial_3/grpo:/data:ro -v $RUN:/out -w /repo --entrypoint python $IMG -u -m decomp_data.eval_policy \
        --model /base/Qwen3-0.6B --adapter /out/$ad --data /data/grpo_$split.jsonl --no-thinking --batch_size 8 \
        --max_new_tokens 4096 --embedder /models/bge-small-en-v1.5 --seed $s --out /out/$out > $out/run.log 2>&1
      local rc=$?; local secs=$(( $(date +%s) - t0 )); kill $VP
      local flag=""; [ $secs -gt 3600 ] && flag=" OVER_60_MIN"
      echo "[$k/$N] ${1}_ep$2 $split seed=$s rc=$rc secs=$secs peak_vram_mib=$(peak $out/vram.csv)$flag $(tail -1 $out/run.log | cut -c1-160)"
    done
  done
}

sft c
evals c 3; evals c 1
sft d
evals d 3; evals d 1
evals c 2; evals d 2
echo "finished $(date -Is)"
