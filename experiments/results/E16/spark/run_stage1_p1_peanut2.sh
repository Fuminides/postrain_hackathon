#!/bin/bash
# E16 stage 1: share 1 of 3 of the plausibility scores, moved to PEANUT2 after the 09:23 crash on PEANUT (that share
# died with every MPS client there). Waits until PEANUT2's shares 2 and 3 end, then runs share 1 as two halves
# (records 1/6 and 4/6, whose union is share 1/3) and copies all scores to PEANUT.
# Run on PEANUT2, detached, from the repo root:
#   setsid nohup bash experiments/results/E16/spark/run_stage1_p1_peanut2.sh > runs/e16/stage1/p1_peanut2.log 2>&1 &
cd "$(git rev-parse --show-toplevel)" || exit 1
PY=/home/fumanal/micromamba/envs/gpu-lab/bin/python
S=experiments/results/E16/spark/plausibility_score.py
D=runs/e16/stage1
export HF_HUB_OFFLINE=1 OMP_NUM_THREADS=3
while pgrep -f "plausibility_score.py .*--part [23]/3" > /dev/null; do sleep 30; done
echo "[stage1] $(date -u +%H:%M) shares 2 and 3 done; share 1 as 1/6 and 4/6"
for i in 1 4; do
  $PY -u $S $D/items.jsonl $D/scores_p1_$i.jsonl --part $i/6 > $D/score_p1_$i.log 2>&1 &
done
wait
echo "[stage1] $(date -u +%H:%M) share 1 done: $(cat $D/scores_p1_*.jsonl | wc -l) items"
rsync -a $D/scores_p2.jsonl $D/scores_p3.jsonl $D/scores_p1_1.jsonl $D/scores_p1_4.jsonl peanut:Documents/GitHub/postrain_hackathon/$D/ \
  && echo "[stage1] copied to PEANUT" || echo "[stage1] copy to PEANUT FAILED"
