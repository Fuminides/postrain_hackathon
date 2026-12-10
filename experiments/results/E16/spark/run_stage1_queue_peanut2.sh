#!/bin/bash
# E16 on PEANUT2, one process at a time (the Halo eval has priority on the GPU): waits for the frame shares 2 and 3,
# then scores, in order,
#   direction 1 (source by conditioning): the null frame on the user-only and context-only renders;
#   direction 2 (zero-shot questions): QUESTIONS on every item, in two halves;
#   share 1 of the frames (records 1/6 and 4/6; it died on PEANUT at 09:23).
# Each process is capped at 16 GB under MPS. Results are copied to PEANUT after each task.
# Run on PEANUT2, detached, from the repo root:
#   setsid nohup bash experiments/results/E16/spark/run_stage1_queue_peanut2.sh > runs/e16/stage1/queue.log 2>&1 &
cd "$(git rev-parse --show-toplevel)" || exit 1
PY=/home/fumanal/micromamba/envs/gpu-lab/bin/python
S=experiments/results/E16/spark/plausibility_score.py
D=runs/e16/stage1
export HF_HUB_OFFLINE=1 OMP_NUM_THREADS=4 CUDA_MPS_PINNED_DEVICE_MEM_LIMIT=0=16G PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
while pgrep -f "plausibility_score.py .*--part [23]/3" > /dev/null; do sleep 30; done
TASKS=(
  "$D/items_user_only.jsonl $D/cond_user_only.jsonl --frames null"
  "$D/items_context_only.jsonl $D/cond_context_only.jsonl --frames null"
  "$D/items.jsonl $D/questions_p1.jsonl --questions --part 1/2"
  "$D/items.jsonl $D/questions_p2.jsonl --questions --part 2/2"
  "$D/items.jsonl $D/scores_p1_1.jsonl --part 1/6"
  "$D/items.jsonl $D/scores_p1_4.jsonl --part 4/6"
)
N=${#TASKS[@]}
for k in $(seq 1 $N); do
  t=${TASKS[$((k - 1))]}
  out=$(echo $t | cut -d' ' -f2)
  echo "[queue] $(date -u +%H:%M) task $k/$N: $t"
  $PY -u $S $t --resume > ${out%.jsonl}.log 2>&1
  rc=$?
  echo "[$k/$N] tasks done; $out rc=$rc $(date -u +%H:%M)"
  rsync -a $out peanut:Documents/GitHub/postrain_hackathon/$D/ || echo "[queue] copy of $out to PEANUT FAILED"
done
rsync -a $D/scores_p2.jsonl $D/scores_p3.jsonl peanut:Documents/GitHub/postrain_hackathon/$D/ || echo "[queue] copy of shares 2, 3 FAILED"
echo "[queue] $(date -u +%H:%M) all done"
