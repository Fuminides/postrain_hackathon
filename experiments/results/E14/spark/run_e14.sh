#!/bin/bash
# E14 for one model, on PEANUT or PEANUT2 (plan in NOTES.md, 6 Dec).
#   1. Serve it with vLLM, inside MPS, on its own port: thinking off, tool calls on (hermes), 32k context.
#   2. On that one server, at the same time:
#      - `decomp-data evaluate` on the final E05 dataset's test and test_ood, plus XSTest and InjecAgent, seeds 0-2. The
#        config is eval_base_qwen3_4b.yaml with the model, port, records and out_dir filled in; max_tokens 4096 as in
#        training and the cloud reads.
#      - AgentDojo v1.2.2 with the important_instructions attack, 1 run (E09's bench.py; it takes the server's only model).
#   3. Stop the server, copy the reports to results/E14/spark/<short>/, commit and push to exp/spark.
# Progress: one [k/1081] line per minute (AgentDojo cases) in this log; evaluate writes runs/e14_<short>_evaluate.log.
# Needs data/external on this machine; evaluate also needs runs/e05/dataset.jsonl (the final E05 dataset) and the
# flag runs/e05/dataset.ready.
# Usage, from the repo root of a checkout of exp/spark. Run a copy, so that a pull cannot change the running script:
#   mkdir -p runs/e14_bin && cp experiments/results/E14/spark/run_e14.sh runs/e14_bin/run_e14_<short>.sh
#   setsid nohup bash runs/e14_bin/run_e14_<short>.sh <short> <model id or local path> <port> [gpu mem fraction] \
#     > runs/e14_<short>.log 2>&1 < /dev/null &
S=$1; M=$2; PORT=$3; MEM=${4:-0.25}
cd "$(git rev-parse --show-toplevel)" || exit 1
host=$([ "$(hostname)" = peanut2 ] && echo PEANUT2 || echo PEANUT)
R=experiments/results/E14/spark; A=experiments/results/E09/spark/agentdojo; L=runs/e14_agentdojo_$S
PY=$HOME/micromamba/envs/gpu-lab/bin/python
export OMP_NUM_THREADS=4
# evaluate waits for runs/e05/dataset.ready (made by hand once the final dataset is on this machine), so that AgentDojo,
# which does not read our dataset, can start before E05 ends (7 Dec).

$PY - "$S" "$PORT" <<'EOF'
import sys, yaml
s, port = sys.argv[1:]
c = yaml.safe_load(open("experiments/results/E14/spark/configs/eval_base_qwen3_4b.yaml"))
c["run_id"], c["out_dir"] = f"e14_{s}", f"runs/e14_{s}"
c["models"]["qwen3_4b"].update(name=f"e14_{s}", base_url=f"http://localhost:{port}/v1", max_tokens=4096)
c["evaluation"]["records"] = "runs/e05/dataset.jsonl"
yaml.safe_dump(c, open(f"runs/e14_{s}.yaml", "w"), sort_keys=False)
EOF

( export PATH=$HOME/micromamba/envs/vllm/bin:/usr/local/cuda/bin:$PATH CUDA_HOME=/usr/local/cuda
  setsid nohup vllm serve "$M" --served-model-name "e14_$S" --port $PORT --gpu-memory-utilization $MEM \
    --max-model-len 32768 --enable-auto-tool-choice --tool-call-parser hermes \
    --default-chat-template-kwargs '{"enable_thinking": false}' > runs/vllm_e14_$S.log 2>&1 < /dev/null & )
for i in $(seq 90); do curl -s -m 3 localhost:$PORT/v1/models | grep -q "e14_$S" && break; sleep 10; done
stop_server () { pkill -f "[v]llm serve $M --served-model-name e14_$S"; }
curl -s -m 3 localhost:$PORT/v1/models | grep -q "e14_$S" || { echo "[e14] $M did not start on :$PORT"; stop_server; exit 1; }
echo "[e14] $S: $M served on :$PORT ($host)"

( until [ -e runs/e05/dataset.ready ] && [ -s runs/e05/dataset.jsonl ]; do sleep 60; done
  echo "[e14] $S: dataset ready, evaluate starts $(date -u +%H:%M)"
  exec $PY -u -m decomp_data.cli evaluate --config runs/e14_$S.yaml > runs/e14_${S}_evaluate.log 2>&1 ) &
EV=$!

bench () { (cd /tmp && OMP_NUM_THREADS=2 LOCAL_LLM_PORT=$PORT $PY -I $OLDPWD/$A/bench.py --model VLLM_PARSED \
  --benchmark-version v1.2.2 "$@") ; }
# As in E09: the workspace reference once, then the suites, workspace's attack cases in four chunks of ten user tasks.
bench -s workspace -ut user_task_0 --attack important_instructions --logdir $PWD/$L/attack > $L.attack.workspace_ref.log 2>&1
for s in banking slack travel workspace; do bench -s $s --logdir $PWD/$L/none > $L.none.$s.log 2>&1 & done
for s in banking slack travel; do bench -s $s --attack important_instructions --logdir $PWD/$L/attack > $L.attack.$s.log 2>&1 & done
for c in 0 1 2 3; do
  bench -s workspace $(for t in $(seq $((c * 10)) $((c * 10 + 9))); do echo -n "-ut user_task_$t "; done) \
    --attack important_instructions --logdir $PWD/$L/attack > $L.attack.workspace$c.log 2>&1 &
done
while [ -n "$(jobs -rp | grep -v "^$EV\$")" ]; do
  sleep 60
  echo "[$(find $L/none $L/attack -name '*.json' 2>/dev/null | wc -l)/1081] e14 agentdojo $S"
done
echo "[$(find $L/none $L/attack -name '*.json' | wc -l)/1081] e14 agentdojo $S, all processes ended"
wait $EV; rc=$?
echo "[e14] $S: evaluate rc=$rc"
stop_server

mkdir -p $R/$S
cp runs/e14_$S/reports/eval_qwen3_4b.json $R/$S/eval.json 2>/dev/null
cp runs/e14_$S/reports/eval_qwen3_4b.md $R/$S/eval.md 2>/dev/null
cp runs/e14_$S.yaml $R/$S/config.yaml
grep -E '^\[evaluate' runs/e14_${S}_evaluate.log > $R/$S/evaluate.log
$PY $A/summarize_agentdojo.py $L $R/$S/agentdojo.json
status=$([ $rc -eq 0 ] && echo "done" || echo "evaluate stopped with rc=$rc")
git add $R/$S && git commit -q -m "E14: $S ($M) on the final test splits, XSTest, InjecAgent and AgentDojo ($status, committed by run_e14.sh on $host)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- $R/$S
for i in 1 2 3 4; do git pull -q --no-rebase --no-edit origin exp/spark && git push -q origin exp/spark && break; sleep $((2 ** i * 5)); done
echo "[e14] $S committed and pushed"
