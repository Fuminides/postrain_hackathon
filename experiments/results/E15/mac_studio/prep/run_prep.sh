#!/bin/bash
# E15 prep (hand-off task H006): every table and figure of this folder, from the repository root.
#   bash experiments/results/E15/mac_studio/prep/run_prep.sh [pilot results folder] [pilot run dir]
# For the final run: add the trained checkpoints to models.yaml, fetch their rows, and pass pilot_v2's folders.
set -euo pipefail
OUT=experiments/results/E15/mac_studio/prep
PY=.venv/bin/python
PILOT_RESULTS=${1:-experiments/results/E02/spark/pilot}
PILOT_RUN=${2:-runs/pilot_v1}
cd experiments/scripts
echo "[1/4] external benchmarks"; ../../$PY -u e15_external.py --models ../../$OUT/models.yaml --out ../../$OUT
echo "[2/4] E14 table";           ../../$PY -u e15_eval_table.py --models ../../$OUT/models.yaml --out ../../$OUT
echo "[3/4] gap figure";          ../../$PY -u e15_gap.py --models ../../$OUT/models.yaml --out ../../$OUT
cd ../..
echo "[4/4] pilot QC table";      $PY -u experiments/scripts/e15_pilot_qc.py --results $PILOT_RESULTS \
                                      $( [ -d "$PILOT_RUN" ] && echo --run $PILOT_RUN ) --out $OUT
