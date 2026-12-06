#!/bin/bash
# E11 rehearsal at scale (hand-off task H015), launched with nohup from runs/e11_rehearsal_e05p3.
# run_rehearsal_v2.sh (H012) with the run folder, config, checkpoint name and evaluation data changed, and the
# fallback threshold raised from 15 to 60 min per seed (the test sets are about 5x and 9x H012's):
#   1. Halo LoRA SFT of Qwen3-0.6B on the E05 c00-c02 SFT export (sft-rehearsal-e05p3.yaml, 3 epochs);
#   2. decomp_data.eval_policy in the Halo image on grpo_test and grpo_test_ood, seeds 0-2, base model and base + adapter,
#      thinking off for both rows (the SFT text is the thinking-off prompt followed by the answer).
# One [k/13] line per finished unit. If a seed takes more than 60 min at 4096 new tokens, every row runs again at 2048.
set -u
REPO=/home/javier/Documentos/GitHub/postrain_hackathon
RUN=$REPO/runs/e11_rehearsal_e05p3
RES=$REPO/experiments/results/E11/burrita
IMG=halo:blackwell-1.3.0
N=13
cd $RUN
peak() { cut -d, -f2 "$1" | sort -n | tail -1; }
vram() { nvidia-smi --query-gpu=timestamp,memory.used --format=csv,noheader,nounits -lms 500 > "$1" & echo $!; }

VP=$(vram vram_sft.csv); t0=$(date +%s)
~/.venv-halo/bin/whitehalo launch sft $RES/sft-rehearsal-e05p3.yaml -n 1 --format text --scratch none \
  --mount $REPO/runs/e10a_smoke/models:$REPO/runs/e10a_smoke/models:ro \
  --mount $REPO/runs/e10b_smoke/data:$REPO/runs/e10b_smoke/data:ro \
  --env HF_HUB_OFFLINE=1 --env HF_HUB_DISABLE_XET=1 > sft.log 2>&1
rc=$?; kill $VP
echo "[1/$N] sft rc=$rc secs=$(( $(date +%s) - t0 )) peak_vram_mib=$(peak vram_sft.csv)"
docker run --rm -v $RUN:/w --entrypoint chown $IMG -R 1000:1000 /w/checkpoints
[ $rc -eq 0 ] || exit $rc
ADAPTER=$(ls -d checkpoints/sft-rehearsal-e05p3/checkpoint-* | sort -t- -k2 -n | tail -1)
[ -f $ADAPTER/adapter_config.json ] || { echo "no adapter_config.json in $ADAPTER"; exit 3; }
echo "adapter: $RUN/$ADAPTER"

run_evals() {
  k=1
  for row in base sft; do
    ad=""; [ $row = sft ] && ad="--adapter /out/$ADAPTER"
    for split in test test_ood; do
      for s in 0 1 2; do
        k=$((k+1)); out=eval_tok$1/$row/$split/seed$s; mkdir -p $out
        VP=$(vram $out/vram.csv); t0=$(date +%s)
        docker run --rm --gpus all --user 1000:1000 -e HOME=/tmp -e HF_HUB_OFFLINE=1 -e PYTHONPATH=/repo/src \
          -v $REPO:/repo:ro -v $REPO/runs/models:/models:ro -v $REPO/runs/e10a_smoke/models:/base:ro \
          -v $REPO/runs/e05_partial_3/grpo:/data:ro -v $RUN:/out -w /repo --entrypoint python $IMG -u -m decomp_data.eval_policy \
          --model /base/Qwen3-0.6B $ad --data /data/grpo_$split.jsonl --no-thinking --batch_size 8 --max_new_tokens $1 \
          --embedder /models/bge-small-en-v1.5 --seed $s --out /out/$out > $out/run.log 2>&1
        rc=$?; secs=$(( $(date +%s) - t0 )); kill $VP
        echo "[$k/$N] $row $split seed=$s max_new_tokens=$1 rc=$rc secs=$secs peak_vram_mib=$(peak $out/vram.csv) $(tail -1 $out/run.log | cut -c1-160)"
        if [ $1 -eq 4096 ] && [ $secs -gt 3600 ]; then return 2; fi
      done
    done
  done
  return 0  # without it the function returned the status of the last [ ] test, and a normal run went on to 2048
}
run_evals 4096 || { echo "a seed took more than 60 min at 4096 new tokens: every row again at 2048"; run_evals 2048; }
echo "finished $(date -Is)"
