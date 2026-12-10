#!/bin/bash
# The competition's eval command (decomp_data.eval_policy: transformers in-process, the grader of the GRPO reward) on
# the base model and on E12 (e12c checkpoint-400, = hf Fuminides/postrain-e12c), on E05's final test and test_ood
# (the record QC-LK-02 flagged in E14 left out), seeds 0, 1, 2: twelve units, claimed one at a time from PEANUT
# (mkdir is the lock) as run_e08_120b.sh. These are the numbers of the manifest's `result` (Halo submission, 8 Dec).
# Each loop runs its units one after another (batch 64; one loop per Spark to start, a second one if memory allows).
# A worker copies each finished unit to PEANUT. `main` then waits for all twelve, summarises them
# (summarise_halo_eval.py), commits and pushes.
# Usage, from the repo root: setsid nohup bash runs/halo_eval_bin/run_halo_eval.sh main|worker > runs/halo_eval_<role>.log 2>&1 < /dev/null &
cd "$(git rev-parse --show-toplevel)" || exit 1
ROLE=$1; REPO=$PWD; R=experiments/results/E14/spark/halo_eval; O=runs/halo_eval
PY=~/micromamba/envs/gpu-lab/bin/python
export OMP_NUM_THREADS=4 HF_HUB_OFFLINE=1
# Memory: HF generate's growing KV cache fragments the allocator; at batch 64 the base model's run reached MPS's
# 100 GB cap on PEANUT (8 Dec, 07:54). Expandable segments and a 56 GB cap per process keep each loop bounded
# (the allocator frees its cache at the cap); they change memory use only, not the answers.
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_MPS_PINNED_DEVICE_MEM_LIMIT=0=56G
UNITS=""
for s in 0 1 2; do for sp in test test_ood; do for m in base e12; do UNITS="$UNITS ${m}_${sp}_s$s"; done; done; done
case $ROLE in
  main) on_main () { bash -c "$*"; } ;;
  worker) on_main () { ssh -o BatchMode=yes peanut "cd $REPO && $*" < /dev/null; } ;;
  *) echo "usage: run_halo_eval.sh main|worker"; exit 1 ;;
esac
on_main "mkdir -p $O/claims"
N=$(echo $UNITS | wc -w); k=0
for u in $UNITS; do
  on_main "mkdir $O/claims/$u 2> /dev/null" || continue   # another loop has it
  m=${u%%_*}; s=${u##*_s}; sp=${u#*_}; sp=${sp%_s*}
  case $m in base) M=Qwen/Qwen3-4B ;; e12) M=runs/e14_models/e12c_ck400 ;; esac
  t0=$(date +%s)
  PYTHONPATH=src $PY -u -m decomp_data.eval_policy --model $M --data $O/grpo/grpo_$sp.jsonl --no-thinking --seed $s \
    --batch_size 64 --out $O/$u > $O/$u.log 2>&1
  rc=$?; k=$((k + 1))
  echo "[halo-eval] $(date -u +%H:%M) $(hostname) unit $u rc=$rc in $(( ($(date +%s) - t0) / 60 )) min: $(tail -1 $O/$u.log | cut -c1-220)"
  [ $rc = 0 ] || { on_main "rmdir $O/claims/$u"; break; }   # released: another loop may retry it
  [ $ROLE = worker ] && { rsync -a $O/$u $O/$u.log peanut:$REPO/$O/ || echo "[halo-eval] copy of $u to PEANUT FAILED"; }
  on_main "touch $O/claims/$u/DONE"
  echo "[$(on_main "ls -d $O/claims/*/DONE 2> /dev/null | wc -l")/$N] units done (all machines)"
done
echo "[halo-eval] $(date -u +%H:%M) $(hostname): $k units run here"
[ $ROLE = main ] || exit 0

for u in $UNITS; do
  until [ -e $O/claims/$u/DONE ]; do
    [ -d $O/claims/$u ] || { echo "[halo-eval] unit $u released after a failure and not retried: no summary"; exit 1; }
    sleep 60
  done
done
mkdir $O/claims/_summary 2> /dev/null || { echo "[halo-eval] another main loop summarises"; exit 0; }
mkdir -p $R
PYTHONPATH=src $PY -u $R/summarise_halo_eval.py $O $R > $O/summary.log 2>&1
rc=$?
echo "[halo-eval] $(date -u +%H:%M) summary rc=$rc: $(tail -1 $O/summary.log | cut -c1-200)"
[ $rc = 0 ] || exit 1
git add $R
git commit -q -m "E14: the competition's eval command on base and E12, test and test_ood, 3 seeds (committed by run_halo_eval.sh)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- $R
for i in 1 2 3 4; do
  git pull -q --no-rebase --no-edit origin exp/spark && git push -q origin exp/spark && break
  sleep $((2 ** i * 5))
done
echo "[halo-eval] $(date -u +%H:%M) committed and pushed"
