#!/bin/bash
# E05 on a Spark whose AgentDojo run (E09) is still going: waits for run_agentdojo.sh to end and for its vLLM server to
# leave port 8000, then becomes run_e05.sh <role> (exec, so that PEANUT's main still finds PEANUT2's runner by name).
# Usage, from the repo root: setsid nohup bash experiments/results/E05/spark/after_agentdojo.sh main|worker > runs/e05_<role>.log 2>&1 < /dev/null &
cd "$(git rev-parse --show-toplevel)" || exit 1
echo "[e05] waiting for the AgentDojo run on $(hostname) to end"
while pgrep -f "bash experiments/results/E09/spark/agentdojo/[r]un_agentdojo.sh" > /dev/null; do sleep 30; done
while curl -s -m 3 localhost:8000/v1/models > /dev/null; do sleep 10; done
echo "[e05] AgentDojo ended; starting run_e05.sh $1"
exec bash experiments/results/E05/spark/run_e05.sh "$1"
