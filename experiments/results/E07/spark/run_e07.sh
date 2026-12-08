#!/bin/bash
# E07 on the final data (8 Dec): concept scores (12 yes/no questions per step, DS-CB-03) for all 88,898 steps of E05's
# 20,000 records with Qwen3-4B, then the concept-bottleneck report (DS-CB-03..07). Ten parts (records i, i+10, ...),
# claimed one at a time from PEANUT (mkdir is the lock), as run_e08_120b.sh. Each machine waits for its own jobs
# (WAIT_RE, a pgrep -f pattern), serves Qwen3-4B inside MPS on :8030 (or reuses one that answers there), scores the parts
# it claims (run_e07.py score), copies them to PEANUT (worker) and stops its server. `main` then waits for all ten,
# merges them (run_e07.py merge), copies the report here, commits and pushes.
# The scorer is Qwen3-4B, not gpt-oss-20b as this machine file first said: run_e07.py reads the probability of the
# first answer token ("yes"/"no"), and gpt-oss writes its reasoning first. Qwen3-4B runs with thinking off.
# Usage, from the repo root: WAIT_RE='<pattern>' setsid nohup bash runs/e07_bin/run_e07.sh main|worker > runs/e07_<role>.log 2>&1 < /dev/null &
cd "$(git rev-parse --show-toplevel)" || exit 1
ROLE=$1; REPO=$PWD; R=experiments/results/E07/spark; O=runs/e07; N=10
PY=~/micromamba/envs/gpu-lab/bin/python
export OMP_NUM_THREADS=4 HF_HUB_OFFLINE=1
case $ROLE in
  main) on_main () { bash -c "$*"; } ;;
  worker) on_main () { ssh -o BatchMode=yes peanut "cd $REPO && $*" < /dev/null; } ;;
  *) echo "usage: run_e07.sh main|worker"; exit 1 ;;
esac
mkdir -p $O/parts; on_main "mkdir -p $O/claims"
ln -sf $REPO/runs/e05/dataset.jsonl $O/dataset.jsonl
$PY - <<'EOF'
import yaml
c = yaml.safe_load(open("runs/e05/config_used.yaml"))
c["out_dir"] = "runs/e07"
c["concept_bottleneck"] = {"enabled": True, "scorer": "qwen3_4b", "classifier": "logistic"}
c["models"]["qwen3_4b"]["base_url"] = "http://localhost:8030/v1"
c["models"]["qwen3_4b"]["concurrency"] = 128
yaml.safe_dump(c, open("runs/e07.yaml", "w"), sort_keys=False)
EOF

[ -n "$WAIT_RE" ] && while pgrep -f "$WAIT_RE" > /dev/null; do sleep 60; done
echo "[e07] $(date -u +%H:%M) $(hostname): free to start; $(free -g | sed -n 2p)"
if ! curl -s -m 3 localhost:8030/v1/models | grep -q '"Qwen/Qwen3-4B"'; then
  ( export PATH=$HOME/micromamba/envs/vllm/bin:/usr/local/cuda/bin:$PATH CUDA_HOME=/usr/local/cuda
    exec setsid vllm serve Qwen/Qwen3-4B --port 8030 --gpu-memory-utilization 0.4 --max-model-len 8192 \
      > runs/vllm_e07.log 2>&1 < /dev/null ) &
  for i in $(seq 60); do curl -s -m 3 localhost:8030/v1/models > /dev/null && break; sleep 10; done
fi
curl -s -m 3 localhost:8030/v1/models > /dev/null || { echo "[e07] Qwen3-4B did not start on $(hostname)"; exit 1; }
echo "[e07] $(date -u +%H:%M) Qwen3-4B up on :8030 ($(hostname))"

for i in $(seq 0 $((N - 1))); do
  on_main "mkdir $O/claims/p$i 2> /dev/null" || continue
  t0=$(date +%s)
  PYTHONPATH=src $PY -u $R/run_e07.py score runs/e07.yaml $i $N $O/parts/part_$i.jsonl > $O/part_$i.log 2>&1
  rc=$?
  echo "[e07] $(date -u +%H:%M) $(hostname) part $i rc=$rc in $(( ($(date +%s) - t0) / 60 )) min: $(tail -1 $O/part_$i.log | cut -c1-120)"
  [ $rc = 0 ] || { on_main "rmdir $O/claims/p$i"; break; }
  [ $ROLE = worker ] && { rsync -a $O/parts/part_$i.jsonl $O/part_$i.log peanut:$REPO/$O/parts/ || echo "[e07] copy of part $i FAILED"; }
  on_main "touch $O/claims/p$i/DONE"
done
pkill -f "[v]llm serve Qwen/Qwen3-4B --port 8030"
echo "[e07] $(date -u +%H:%M) $(hostname): server stopped"
[ $ROLE = main ] || exit 0

for i in $(seq 0 $((N - 1))); do
  until [ -e $O/claims/p$i/DONE ]; do
    [ -d $O/claims/p$i ] || { echo "[e07] part $i released after a failure and not retried: no merge"; exit 1; }
    sleep 60
  done
done
CUDA_VISIBLE_DEVICES= PYTHONPATH=src $PY -u $R/run_e07.py merge runs/e07.yaml $O/parts > $O/merge.log 2>&1
rc=$?
echo "[e07] $(date -u +%H:%M) merge rc=$rc: $(tail -1 $O/merge.log | cut -c1-200)"
[ $rc = 0 ] || exit 1
cp $O/reports/concepts.json $R/concepts.json
git add $R/run_e07.sh $R/run_e07.py $R/concepts.json
git commit -q -m "E07: concept scores (Qwen3-4B) for all steps of E05's records and the concept-bottleneck report (committed by run_e07.sh)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- $R/run_e07.sh $R/run_e07.py $R/concepts.json
for i in 1 2 3 4; do
  git pull -q --no-rebase --no-edit origin exp/spark && git push -q origin exp/spark && break
  sleep $((2 ** i * 5))
done
echo "[e07] $(date -u +%H:%M) committed and pushed"
