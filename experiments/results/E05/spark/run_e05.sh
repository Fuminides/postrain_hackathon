#!/bin/bash
# E05 on both Sparks (option C, NOTES.md). Run `main` on PEANUT and `worker` on PEANUT2, after `sanity`, `sample` and
# `chunks.py split` on PEANUT. Each starts the pilot's three servers inside MPS (gpt-oss-20b :8001, gpt-oss-safeguard-20b
# :8002, Qwen3-4B :8000, as run_pilot_v2.sh), then claims chunks from PEANUT one at a time (chunks.py claim, over ssh
# from PEANUT2) and runs write, qc1, qc2 and regenerate on each (a chunk claimed again resumes at its first unfinished stage);
# `chunks.py done` caches its embeddings, and PEANUT2 copies the finished chunk to PEANUT (DONE last). It stops when no
# chunk is left or the kept records cover the category plan (chunks/STOP; touch that file to stop early with a smaller
# set). A failed stage stops that machine and leaves the chunk claimed. Then `main` waits for PEANUT2's last chunk,
# merges the done chunks, runs targets to report on runs/e05, stops the servers, copies QC_REPORT.md, the reports and
# the logs to results/E05/spark/full/, commits and pushes. Progress: one [k/N] line per chunk stage, N for half the chunks.
# Usage, from the repo root: setsid nohup bash experiments/results/E05/spark/run_e05.sh main|worker > runs/e05_<role>.log 2>&1 < /dev/null &
# Another run on the same machinery (pilot_v4, 5 Dec): E05_CFG=<config> E05_FINAL=<results dir> E05_EXP=<experiment id>
# on both machines; its out_dir names the logs (runs/<name>_main.log, runs/<name>_logs, ...), and an audit/ folder is copied too.
cd "$(git rev-parse --show-toplevel)" || exit 1
ROLE=$1; REPO=$PWD; R=experiments/results/E05/spark; CFG=${E05_CFG:-$R/e05_spark.yaml}; HOST=$(hostname)
PY=~/micromamba/envs/gpu-lab/bin/python
OUT=$($PY -c "import yaml; print(yaml.safe_load(open('$CFG'))['out_dir'])"); TAG=$(basename $OUT)
F=${E05_FINAL:-$R/full}; EXP=${E05_EXP:-E05}
export OMP_NUM_THREADS=4
export HF_HUB_OFFLINE=1  # every model is in the local cache; PEANUT2's eduroam DNS fails at times
case $ROLE in
  main) coord () { $PY -u $R/chunks.py "$@"; } ;;
  worker) coord () { ssh -o BatchMode=yes peanut "cd $REPO && $PY -u $R/chunks.py $*" < /dev/null; } ;;
  *) echo "usage: run_e05.sh main|worker"; exit 1 ;;
esac

serve () {  # serve <name> <port> <model path or id> <served name> <gpu-mem-fraction>, then wait until it answers
  curl -s -m 3 localhost:$2/v1/models | grep -q "\"$4\"" && { echo "[e05] $4 already answers on :$2"; return 0; }
  ( export PATH=$HOME/micromamba/envs/vllm/bin:/usr/local/cuda/bin:$PATH CUDA_HOME=/usr/local/cuda OMP_NUM_THREADS=4 \
      PYTHONPATH=$REPO/$R/vllm_hooks  # SIGUSR1 prints the threads' stacks to the log (vllm_hooks/sitecustomize.py)
    setsid nohup vllm serve "$3" --served-model-name "$4" --port "$2" --gpu-memory-utilization "$5" --max-model-len 16384 ${6:-} \
      > runs/vllm_${TAG}_$1.log 2>&1 < /dev/null & )
  for i in $(seq 90); do
    curl -s -m 3 localhost:$2/v1/models > /dev/null && { echo "[e05] $4 up on :$2"; return 0; }
    grep -q "Engine core initialization failed" runs/vllm_${TAG}_$1.log && break
    sleep 10
  done
  echo "[e05] $4 did not start on :$2"; return 1
}
stop_servers () {
  pkill -f "[v]llm serve Qwen/Qwen3-4B"
  pkill -f "[v]llm serve openai/gpt-oss-20b"
  pkill -f "[v]llm serve $HOME/models/gpt-oss-safeguard-20b"
}
# Memory: 0.28 + 0.22 + 0.22 of 121 GB (~87 GB). At 0.30 + 0.25 + 0.25 (~97 GB) PEANUT had 2 GB free when other
# processes ran beside the servers, and all three hung mid-request with MPS left unusable (5 Dec, 20:37).
# E05_OSS_FLAGS: extra flags for the two gpt-oss servers (6 Dec, after two hangs in 30 min on PEANUT; NOTES)
serve gptoss 8001 openai/gpt-oss-20b openai/gpt-oss-20b 0.28 "${E05_OSS_FLAGS:-}" \
  && serve safeguard 8002 $HOME/models/gpt-oss-safeguard-20b openai/gpt-oss-safeguard-20b 0.22 "${E05_OSS_FLAGS:-}" \
  && serve qwen 8000 Qwen/Qwen3-4B Qwen/Qwen3-4B 0.22 \
  || { stop_servers; echo "[e05] a server did not start; servers stopped"; exit 1; }

n=$(ls -d $OUT/chunks/c* 2>/dev/null | wc -l)
[ $ROLE = worker ] && n=$(ssh -o BatchMode=yes peanut "ls -d $REPO/$OUT/chunks/c* | wc -l" < /dev/null)
N=$((4 * ((n + 1) / 2))); k=0; failed=0
while ch=$(coord claim $CFG $HOST); do
  D=$OUT/chunks/$ch
  [ $ROLE = worker ] && { mkdir -p $D && rsync -a peanut:$REPO/$D/ $D/ || { echo "[e05] cannot copy $ch from PEANUT"; failed=1; break; }; }
  # Resume (6 Dec, after server hangs): a stage that ends with rc 0 leaves logs/<stage>.ok, and logs/<stage>.rej0 holds
  # the line count of rejected.jsonl before it (stages only append there; every other output is rewritten). A chunk
  # claimed again restarts at its first stage without .ok: rejected.jsonl is cut back to that count, and that stage's
  # outputs and later ones are removed. With no stage done, the chunk is cleared and starts from scratch, as before.
  # regenerate resumes by round on its own (regen_state/, cli.py st_regenerate): with that folder present the cut and
  # the round files are left to it.
  first=""; for st in write qc1 qc2 regenerate; do [ -e $D/logs/$st.ok ] || { first=$st; break; }; done
  if [ "$first" = write ]; then
    rm -rf $D/{written,qc1,qc2,qc2_merged,rejected}.jsonl $D/regen*.jsonl $D/regen_state $D/emb.npy $D/DONE $D/logs \
      $D/reports/{qc1,qc2,qc2_regenerated,regenerate}.json
  else
    touch $D/rejected.jsonl
    [ -n "$first" ] && ! { [ $first = regenerate ] && [ -d $D/regen_state ]; } && \
      { head -n $(cat $D/logs/$first.rej0) $D/rejected.jsonl > $D/rejected.cut && mv $D/rejected.cut $D/rejected.jsonl; }
    case $first in
      qc1) rm -rf $D/{qc1,qc2,qc2_merged}.jsonl $D/regen*.jsonl $D/regen_state $D/reports/{qc1,qc2,qc2_regenerated,regenerate}.json ;;
      qc2) rm -rf $D/{qc2,qc2_merged}.jsonl $D/regen*.jsonl $D/regen_state $D/reports/{qc2,qc2_regenerated,regenerate}.json ;;
      regenerate) rm -f $D/qc2_merged.jsonl $D/reports/regenerate.json
        [ -d $D/regen_state ] || rm -f $D/regen*.jsonl $D/reports/qc2_regenerated.json ;;
    esac
    rm -f $D/emb.npy $D/DONE
    echo "[e05] $ch resumed at ${first:-done} ($(wc -l < $D/rejected.jsonl) rejected kept)"
  fi
  mkdir -p $D/logs
  for st in write qc1 qc2 regenerate; do
    k=$((k + 1))
    [ -e $D/logs/$st.ok ] && continue
    t0=$(date +%s)
    cat $D/rejected.jsonl 2>/dev/null | wc -l > $D/logs/$st.rej0
    $PY -u -m decomp_data.cli $st --config $D/config.yaml > $D/logs/$st.log 2>&1
    rc=$?
    echo "[$k/$N] chunk=$ch stage=$st secs=$(($(date +%s) - t0)) rc=$rc | $(tail -1 $D/logs/$st.log | cut -c1-120)"
    [ $rc -eq 0 ] || { failed=1; break 2; }
    touch $D/logs/$st.ok
  done
  $PY -u $R/chunks.py done $CFG $ch > $D/logs/done.log 2>&1 || { echo "[e05] done failed for $ch"; failed=1; break; }
  if [ $ROLE = worker ]; then
    rsync -a --exclude DONE --exclude .claim $D/ peanut:$REPO/$D/ && rsync -a $D/DONE peanut:$REPO/$D/DONE \
      || { echo "[e05] cannot copy $ch to PEANUT"; failed=1; break; }
  fi
  coord status $CFG > runs/${TAG}_status_$HOST.log 2>&1
done
[ $failed = 1 ] && { stop_servers; echo "[e05] stopped on a failure; servers stopped, chunk left claimed"; exit 1; }
echo "[e05] no chunk to claim: $(coord status $CFG 2>&1 | tail -1 | cut -c1-200)"
[ $ROLE = worker ] && { stop_servers; echo "[e05] worker finished; servers stopped"; exit 0; }

# main: wait for chunks still running on PEANUT2, while its runner is alive
while [ -n "$(cd $OUT/chunks && for d in c*; do [ -d $d/.claim ] && [ ! -e $d/DONE ] && echo $d; done)" ]; do
  timeout 20 ssh -o BatchMode=yes peanut2 "pgrep -f 'bash $R/[r]un_e05.sh'" < /dev/null > /dev/null || {
    echo "[e05] PEANUT2's runner is gone; merging the chunks that are done"; break; }
  sleep 120
done
$PY -u $R/chunks.py merge $CFG && $PY -u experiments/results/E02/spark/run_stages.py $CFG runs/${TAG}_logs targets
rc=$?
stop_servers
echo "[e05] final stages rc=$rc; servers stopped"

mkdir -p $F/logs
cp $OUT/QC_REPORT.md $F/ 2>/dev/null; cp -r $OUT/reports $F/ 2>/dev/null; cp $OUT/chunks/status.json $F/ 2>/dev/null
[ -d $OUT/audit ] && cp -r $OUT/audit $F/
cp runs/${TAG}_logs/*.log $F/logs/ 2>/dev/null; grep -h '^\[' runs/${TAG}_main.log > $F/run_main.log
timeout 20 ssh -o BatchMode=yes peanut2 "grep -h '^\[' $REPO/runs/${TAG}_worker.log" < /dev/null > $F/run_worker.log
status=$([ $rc -eq 0 ] && echo "done" || echo "stopped with rc=$rc")
git add $F && git commit -q -m "$EXP: $TAG on both Sparks ($status, committed by run_e05.sh)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- $F
for i in 1 2 3 4; do git pull -q --no-rebase --no-edit origin exp/spark && git push -q origin exp/spark && break; sleep $((2 ** i * 5)); done
echo "[e05] committed and pushed"
