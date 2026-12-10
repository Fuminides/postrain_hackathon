#!/bin/bash
# On PEANUT2: wait until its Halo eval loop has ended (no unit left to claim), then judge InjecAgent for all five
# models with the GPU to itself, outside MPS. 8 Dec, ~11:00 UTC: the judge's vLLM server stopped answering twice while
# it shared PEANUT2's GPU with an eval unit (10:37: hung after xgrammar errors; 10:50: never answered a request, even
# a plain one), so it waits for the eval. Run on PEANUT2, detached, from the repo root:
#   setsid nohup bash experiments/results/E14/spark/after_eval_judge_peanut2.sh > runs/e14_judge/after_eval.log 2>&1 &
cd "$(git rev-parse --show-toplevel)" || exit 1
echo "[after-eval] $(date -u +%H:%M) waiting for PEANUT2's eval loop to end"
while pgrep -f "run_halo_eval" > /dev/null; do sleep 60; done
echo "[after-eval] $(date -u +%H:%M) eval loop ended; launching the judge"
SOLO=1 MODELS="base e11 e13b e12b e12c" OUT=runs/e14_judge/injecagent_judge_rest.json \
  bash experiments/results/E14/spark/run_injecagent_judge.sh > runs/e14_judge/injecagent_judge_rest.log 2>&1
echo "[after-eval] $(date -u +%H:%M) judge ended rc=$?"
rsync -a runs/e14_judge/injecagent_judge_rest.json runs/e14_judge/injecagent_judge_rest.log \
  peanut:Documents/GitHub/postrain_hackathon/runs/e14_judge/ && echo "[after-eval] copied to PEANUT"
