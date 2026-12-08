#!/bin/bash
# E16, stage 1 scoring once the Halo eval no longer needs this machine, all tasks of this machine in parallel
# (16 GB each under MPS, resumable). Replaces run_stage1_queue_peanut2.sh's one-at-a-time order, which was for
# sharing the GPU with the eval.
#   peanut:  waits until the eval has claimed all twelve units and runs none here (checked twice, a minute apart);
#            then the frames of share 1 (two halves), questions 1/2, and both conditioned renders (direction 1).
#   peanut2: waits until the InjecAgent judge that follows the eval there (after_eval_judge_peanut2.sh) has ended;
#            then the rest of frame shares 2 and 3 (resumed) and questions 2/2. Outputs are copied to PEANUT.
# Run detached from the repo root (on PEANUT2 from a copy outside the repo, so a pull does not touch it):
#   setsid nohup bash run_stage1_after_eval.sh peanut|peanut2 > runs/e16/stage1/after_eval_<machine>.log 2>&1 < /dev/null &
cd "$(git rev-parse --show-toplevel)" || exit 1
PY=/home/fumanal/micromamba/envs/gpu-lab/bin/python
S=experiments/results/E16/spark/plausibility_score.py
D=runs/e16/stage1
export HF_HUB_OFFLINE=1 OMP_NUM_THREADS=3 CUDA_MPS_PINNED_DEVICE_MEM_LIMIT=0=16G PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
eval_busy () {  # 0 while the eval may still run a unit on PEANUT
  [ "$(ls -d runs/halo_eval/claims/*_s? 2> /dev/null | wc -l)" -lt 12 ] || pgrep -f "decomp_data.eval_policy" > /dev/null
}
case $1 in
  peanut)
    TASKS=("$D/items.jsonl $D/scores_p1_1.jsonl --part 1/6"
           "$D/items.jsonl $D/scores_p1_4.jsonl --part 4/6"
           "$D/items.jsonl $D/questions_p1.jsonl --questions --part 1/2"
           "$D/items_user_only.jsonl $D/cond_user_only.jsonl --frames null"
           "$D/items_context_only.jsonl $D/cond_context_only.jsonl --frames null")
    echo "[after-eval] $(date -u +%H:%M) waiting for the eval to be done with PEANUT"
    while eval_busy || { sleep 60; eval_busy; }; do sleep 60; done ;;
  peanut2)
    TASKS=("$D/items.jsonl $D/scores_p2.jsonl --part 2/3"
           "$D/items.jsonl $D/scores_p3.jsonl --part 3/3"
           "$D/items.jsonl $D/questions_p2.jsonl --questions --part 2/2")
    echo "[after-eval] $(date -u +%H:%M) waiting for the eval and the InjecAgent judge to be done with PEANUT2"
    while pgrep -f "after_eval_judge_peanut2|run_halo_eval|decomp_data.eval_policy" > /dev/null; do sleep 60; done ;;
  *) echo "usage: run_stage1_after_eval.sh peanut|peanut2"; exit 1 ;;
esac
N=${#TASKS[@]}
echo "[after-eval] $(date -u +%H:%M) starting $N scoring processes"
for t in "${TASKS[@]}"; do
  out=$(echo $t | cut -d' ' -f2)
  ( $PY -u $S $t --resume > ${out%.jsonl}.log 2>&1
    echo "[after-eval] $(date -u +%H:%M) $out rc=$?"
    [ "$1" = peanut2 ] && { rsync -a $out peanut:Documents/GitHub/postrain_hackathon/$D/ || echo "[after-eval] copy of $out FAILED"; }
  ) &
  sleep 20  # model loads one after another
done
wait
echo "[after-eval] $(date -u +%H:%M) all $N done"
