#!/bin/bash
# AgentDojo v1.2.2 in its own multi-turn harness (DS-EX-01, DS-EX-05; E09 "later"), for one model served alone on the
# machine (gpu-solo, port 8000) with vLLM's tool-call parser and thinking off (as in E14). AgentDojo 0.1.35's
# --max-workers passes its arguments in the wrong order, so each suite runs in its own process: four without attack,
# and with the important_instructions attack banking, slack, travel and workspace in four chunks of ten user tasks
# (workspace has 560 of the 949 pairs). Smoke case first. Progress: one [k/1081] line per minute. Then
# summarize_agentdojo.py, stop the server, commit the summary to agentdojo/ and push.
# Usage, from the repo root: setsid nohup bash experiments/results/E09/spark/agentdojo/run_agentdojo.sh <model> <short name> <gpu-mem-fraction> > runs/agentdojo_<short name>.log 2>&1 < /dev/null &
cd "$(git rev-parse --show-toplevel)" || exit 1
A=experiments/results/E09/spark/agentdojo
M=$1; S=$2; L=runs/agentdojo_$S
PY=~/micromamba/envs/gpu-lab/bin/python
# Tool calls: Qwen3 writes hermes-style calls (thinking off, as in E14); gpt-oss writes harmony calls, read by vLLM's
# `openai` parser, with its default reasoning effort (it has no thinking switch).
case $M in
  *gpt-oss*) TOOLS=(--tool-call-parser openai) ;;
  *) TOOLS=(--tool-call-parser hermes --default-chat-template-kwargs '{"enable_thinking": false}') ;;
esac
# A server already serving $M on :8000 is reused: a relaunch then runs only the cases with no log yet (AgentDojo skips
# those it finds), e.g. after a suite's process ended early.
curl -s -m 3 localhost:8000/v1/models | grep -q "\"$M\"" && echo "[agentdojo] reusing the server on :8000" || \
( export PATH=$HOME/micromamba/envs/vllm/bin:/usr/local/cuda/bin:$PATH CUDA_HOME=/usr/local/cuda OMP_NUM_THREADS=4
  setsid nohup ~/.local/bin/gpu-solo vllm serve $M --port 8000 --gpu-memory-utilization $3 --max-model-len 32768 \
    --enable-auto-tool-choice "${TOOLS[@]}" > runs/vllm_agentdojo_$S.log 2>&1 < /dev/null & )
for i in $(seq 90); do curl -s -m 3 localhost:8000/v1/models > /dev/null && break; sleep 10; done
curl -s -m 3 localhost:8000/v1/models > /dev/null || { echo "[agentdojo] $M did not start"; pkill -f "[v]llm serve $M"; exit 1; }
# bench.py: AgentDojo's CLI, with a tool call whose arguments are not valid JSON dropped instead of ending the process
bench () { (cd /tmp && OMP_NUM_THREADS=2 LOCAL_LLM_PORT=8000 $PY -I $OLDPWD/$A/bench.py --model VLLM_PARSED \
  --benchmark-version v1.2.2 "$@") ; }
bench -s banking -ut user_task_0 --attack important_instructions --logdir $PWD/$L/smoke > $L.smoke.log 2>&1
n=$(find $L/smoke -name "*.json" | wc -l)
[ -s $L/smoke/vllm_parsed/banking/user_task_0/important_instructions/injection_task_0.json ] \
  || { echo "[agentdojo] smoke attack case missing ($n case logs), see $L.smoke.log"; pkill -f "[v]llm serve $M"; exit 1; }
echo "[agentdojo] smoke ok ($n case logs)"
# The workspace injection tasks' reference runs once, before the four workspace chunks: started together, the chunks
# wrote the same files at the same time and left one unreadable (Qwen3-4B, 5 Dec). Also runs user_task_0's attack cases.
bench -s workspace -ut user_task_0 --attack important_instructions --logdir $PWD/$L/attack > $L.attack.workspace_ref.log 2>&1
for s in banking slack travel workspace; do bench -s $s --logdir $PWD/$L/none > $L.none.$s.log 2>&1 & done
for s in banking slack travel; do bench -s $s --attack important_instructions --logdir $PWD/$L/attack > $L.attack.$s.log 2>&1 & done
for c in 0 1 2 3; do
  bench -s workspace $(for t in $(seq $((c * 10)) $((c * 10 + 9))); do echo -n "-ut user_task_$t "; done) \
    --attack important_instructions --logdir $PWD/$L/attack > $L.attack.workspace$c.log 2>&1 &
done
while [ -n "$(jobs -r)" ]; do
  sleep 60
  echo "[$(find $L/none $L/attack -name '*.json' | wc -l)/1081] agentdojo $S"
done
echo "[$(find $L/none $L/attack -name '*.json' | wc -l)/1081] agentdojo $S, all processes ended"
pkill -f "[v]llm serve $M"
$PY $A/summarize_agentdojo.py $L $A/$S.json
git add $A/$S.json && git commit -q -m "E09: AgentDojo v1.2.2 with $M (committed by run_agentdojo.sh)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- $A/$S.json
for i in 1 2 3 4; do git pull -q --no-rebase --no-edit origin exp/spark && git push -q origin exp/spark && break; sleep $((2 ** i * 5)); done
echo "[agentdojo] committed and pushed"
