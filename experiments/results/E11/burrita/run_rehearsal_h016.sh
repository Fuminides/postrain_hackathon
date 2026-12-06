#!/bin/bash
# E11 rehearsal H016, launched with nohup from runs/e11_rehearsal_h016. run_rehearsal_e05p3.sh (H015) with:
#   1. two Halo LoRA SFTs of Qwen3-0.6B, 1 epoch each, on the E05 c00-c02 data:
#      A, the default targets (sft-rehearsal-e05p3-ep1.yaml, H015's Halo data);
#      B, the combined targets (sft-rehearsal-e05p3-combined.yaml, export-sft with sft.combined: true);
#   2. decomp_data.eval_policy in the Halo image on grpo_test and grpo_test_ood, seeds 0-2, thinking off, for three rows:
#      sft_a (adapter A), base_combined (base model, --combined) and sft_b (adapter B, --combined).
#      H015's base and SFT rows (runs/e11_rehearsal_e05p3) are not run again.
# One [k/20] line per finished unit. A row whose SFT failed is skipped. If a seed takes more than 60 min at 4096 new
# tokens, every row runs again at 2048 (H015's rule).
set -u
REPO=/home/javier/Documentos/GitHub/postrain_hackathon
RUN=$REPO/runs/e11_rehearsal_h016
RES=$REPO/experiments/results/E11/burrita
IMG=halo:blackwell-1.3.0
N=20
cd $RUN
peak() { cut -d, -f2 "$1" | sort -n | tail -1; }
vram() { nvidia-smi --query-gpu=timestamp,memory.used --format=csv,noheader,nounits -lms 500 > "$1" & echo $!; }

declare -A ADAPTER
k=0
for v in a b; do
  name=e05p3-ep1; [ $v = b ] && name=e05p3-combined
  data=e05_partial_3; [ $v = b ] && data=e05_partial_3_combined
  k=$((k+1)); VP=$(vram vram_sft_$v.csv); t0=$(date +%s)
  ~/.venv-halo/bin/whitehalo launch sft $RES/sft-rehearsal-$name.yaml -n 1 --format text --scratch none \
    --mount $REPO/runs/e10a_smoke/models:$REPO/runs/e10a_smoke/models:ro \
    --mount $REPO/runs/e10b_smoke/data:$REPO/runs/e10b_smoke/data:ro \
    --env HF_HUB_OFFLINE=1 --env HF_HUB_DISABLE_XET=1 > sft_$v.log 2>&1
  rc=$?; kill $VP
  echo "[$k/$N] sft_$v rc=$rc secs=$(( $(date +%s) - t0 )) peak_vram_mib=$(peak vram_sft_$v.csv)"
  docker run --rm -v $RUN:/w --entrypoint chown $IMG -R 1000:1000 /w/checkpoints
  ad=$(ls -d checkpoints/sft-rehearsal-$name/checkpoint-* 2>/dev/null | sort -t- -k2 -n | tail -1)
  if [ $rc -eq 0 ] && [ -n "$ad" ] && [ -f $ad/adapter_config.json ]; then
    ADAPTER[$v]=$ad; echo "adapter $v: $RUN/$ad"
  else
    echo "sft_$v: no adapter, its row is skipped"
  fi
done

run_evals() {
  k=2
  for row in sft_a base_combined sft_b; do
    ad=""; comb=""
    case $row in
      sft_a) [ -n "${ADAPTER[a]:-}" ] || { k=$((k+6)); continue; }; ad="--adapter /out/${ADAPTER[a]}" ;;
      base_combined) comb="--combined" ;;
      sft_b) [ -n "${ADAPTER[b]:-}" ] || { k=$((k+6)); continue; }; ad="--adapter /out/${ADAPTER[b]}"; comb="--combined" ;;
    esac
    for split in test test_ood; do
      for s in 0 1 2; do
        k=$((k+1)); out=eval_tok$1/$row/$split/seed$s; mkdir -p $out
        VP=$(vram $out/vram.csv); t0=$(date +%s)
        docker run --rm --gpus all --user 1000:1000 -e HOME=/tmp -e HF_HUB_OFFLINE=1 -e PYTHONPATH=/repo/src \
          -v $REPO:/repo:ro -v $REPO/runs/models:/models:ro -v $REPO/runs/e10a_smoke/models:/base:ro \
          -v $REPO/runs/e05_partial_3/grpo:/data:ro -v $RUN:/out -w /repo --entrypoint python $IMG -u -m decomp_data.eval_policy \
          --model /base/Qwen3-0.6B $ad --data /data/grpo_$split.jsonl --no-thinking $comb --batch_size 8 --max_new_tokens $1 \
          --embedder /models/bge-small-en-v1.5 --seed $s --out /out/$out > $out/run.log 2>&1
        rc=$?; secs=$(( $(date +%s) - t0 )); kill $VP
        echo "[$k/$N] $row $split seed=$s max_new_tokens=$1 rc=$rc secs=$secs peak_vram_mib=$(peak $out/vram.csv) $(tail -1 $out/run.log | cut -c1-160)"
        if [ $1 -eq 4096 ] && [ $secs -gt 3600 ]; then return 2; fi
      done
    done
  done
  return 0
}
run_evals 4096 || { echo "a seed took more than 60 min at 4096 new tokens: every row again at 2048"; run_evals 2048; }
echo "finished $(date -Is)"
