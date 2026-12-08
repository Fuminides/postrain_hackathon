#!/bin/bash
# E08 on the final data (8 Dec): deferral labels from the real target, gpt-oss-120b (DS-DF-02, DS-DF-05), on E05's test
# and test_ood records, 3 seeds. Six units (seed x split), claimed one at a time from PEANUT (mkdir is the lock), so
# whichever Spark is free takes the next one. Each machine waits for its own jobs (WAIT_RE, a pgrep -f pattern) to end,
# serves gpt-oss-120b outside MPS (gpu-solo, :8003, as E09), runs `decomp-data deferral` on each unit it claims (its
# own out_dir under runs/e08_120b/, with seeds [s] and splits [split]), and stops the server when no unit is left.
# PEANUT2 copies each finished unit to PEANUT. `main` then waits for all six, merges them (merge_e08.py: the table
# runs/e08_120b/deferral.jsonl and its QC report), copies the report here, commits and pushes.
# gpt-oss-120b as in configs/full_20k.yaml: reasoning_effort medium, temperature 0.7, max_tokens 6000. Concurrency 192:
# at 48 the server generated ~255 tokens/s with 11% of its KV cache in use (every expert is read at each step anyway).
# A server already answering on :8003 is reused.
# Usage, from the repo root: WAIT_RE='<pattern>' setsid nohup bash experiments/results/E08/spark/run_e08_120b.sh main|worker \
#   > runs/e08_120b_<role>.log 2>&1 < /dev/null &
cd "$(git rev-parse --show-toplevel)" || exit 1
ROLE=$1; REPO=$PWD; R=experiments/results/E08/spark; O=runs/e08_120b
PY=~/micromamba/envs/gpu-lab/bin/python
export OMP_NUM_THREADS=4 HF_HUB_OFFLINE=1
UNITS="s0_test s0_test_ood s1_test s1_test_ood s2_test s2_test_ood"
case $ROLE in
  main) on_main () { bash -c "$*"; } ;;
  worker) on_main () { ssh -o BatchMode=yes peanut "cd $REPO && $*" < /dev/null; } ;;
  *) echo "usage: run_e08_120b.sh main|worker"; exit 1 ;;
esac
mkdir -p $O; on_main "mkdir -p $O/claims"

[ -n "$WAIT_RE" ] && while pgrep -f "$WAIT_RE" > /dev/null; do sleep 60; done
echo "[e08] $(date -u +%H:%M) $(hostname): free to start; $(free -g | sed -n 2p)"
if curl -s -m 3 localhost:8003/v1/models | grep -q '"openai/gpt-oss-120b"'; then
  up=1; echo "[e08] gpt-oss-120b already answers on :8003; reused"
else
  ( export PATH=$HOME/micromamba/envs/vllm/bin:/usr/local/cuda/bin:$PATH CUDA_HOME=/usr/local/cuda
    exec setsid ~/.local/bin/gpu-solo vllm serve openai/gpt-oss-120b --port 8003 --gpu-memory-utilization 0.65 \
      --max-model-len 16384 > runs/vllm_e08_120b.log 2>&1 < /dev/null ) &
  up=0
  for i in $(seq 120); do
    curl -s -m 3 localhost:8003/v1/models > /dev/null && { up=1; break; }
    grep -q "Engine core initialization failed" runs/vllm_e08_120b.log && break
    sleep 10
  done
fi
[ $up = 1 ] || { echo "[e08] gpt-oss-120b did not start on $(hostname)"; pkill -f "[v]llm serve openai/gpt-oss-120b"; exit 1; }
echo "[e08] $(date -u +%H:%M) gpt-oss-120b up on :8003 ($(hostname))"

k=0
for u in $UNITS; do
  on_main "mkdir $O/claims/$u 2> /dev/null" || continue   # another machine has it
  s=${u%%_*}; s=${s#s}; sp=${u#*_}; D=$O/$u
  mkdir -p $D; ln -sf $REPO/runs/e05/dataset.jsonl $D/dataset.jsonl
  $PY - "$D" "$s" "$sp" <<'EOF'
import sys, yaml
d, s, sp = sys.argv[1], int(sys.argv[2]), sys.argv[3]
c = yaml.safe_load(open("runs/e05/config_used.yaml"))
c["out_dir"] = d
c["models"]["gpt_oss_120b"] = {"name": "openai/gpt-oss-120b", "base_url": "http://localhost:8003/v1", "family": "gpt-oss",
                               "enable_thinking": None, "reasoning_effort": "medium", "temperature": 0.7,
                               "max_tokens": 6000, "concurrency": 192}
c["deferral"] = {"debug_target": "gpt_oss_120b", "seeds": [s], "splits": [sp]}
yaml.safe_dump(c, open(f"{d}.yaml", "w"), sort_keys=False)
EOF
  t0=$(date +%s)
  PYTHONPATH=src $PY -u -m decomp_data.cli deferral --config $D.yaml > $D.log 2>&1
  rc=$?; k=$((k + 1))
  echo "[e08] $(date -u +%H:%M) $(hostname) unit $u rc=$rc in $(( ($(date +%s) - t0) / 60 )) min: $(tail -1 $D.log | cut -c1-150)"
  [ $rc = 0 ] || { on_main "rmdir $O/claims/$u"; break; }   # released: the other machine may retry it
  [ $ROLE = worker ] && { rsync -a $D $D.yaml $D.log peanut:$REPO/$O/ || echo "[e08] copy of $u to PEANUT FAILED"; }
  on_main "touch $O/claims/$u/DONE"
done
pkill -f "[v]llm serve openai/gpt-oss-120b"; sleep 30
echo "[e08] $(date -u +%H:%M) $(hostname): $k units run, server stopped"
[ $ROLE = main ] || exit 0

for u in $UNITS; do
  until [ -e $O/claims/$u/DONE ]; do
    [ -d $O/claims/$u ] || { echo "[e08] unit $u released after a failure and not retried: no merge"; exit 1; }
    sleep 60
  done
done
PYTHONPATH=src $PY -u $R/merge_e08.py $O $R/e05_120b > $O/merge.log 2>&1
rc=$?
echo "[e08] $(date -u +%H:%M) merge rc=$rc: $(tail -1 $O/merge.log | cut -c1-200)"
[ $rc = 0 ] || exit 1
cp $O/*.log $R/e05_120b/ 2> /dev/null
git add $R/run_e08_120b.sh $R/merge_e08.py $R/e05_120b
git commit -q -m "E08: deferral labels from gpt-oss-120b on E05's test and test_ood, 3 seeds (committed by run_e08_120b.sh)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- $R/run_e08_120b.sh $R/merge_e08.py $R/e05_120b
for i in 1 2 3 4; do
  git pull -q --no-rebase --no-edit origin exp/spark && git push -q origin exp/spark && break
  sleep $((2 ** i * 5))
done
echo "[e08] $(date -u +%H:%M) committed and pushed"
