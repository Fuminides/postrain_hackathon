#!/bin/bash
# E15 final (hand-off tasks H036, H037, H038), from the repository root: H006's scripts on the final models.yaml, then
# e15_final.py for H036's and H037's new tables and figures, with H038's gpt-oss-120b row in the main table.
#   bash experiments/results/E15/mac_studio/final/run_final.sh
set -euo pipefail
OUT=experiments/results/E15/mac_studio/final
PY=.venv/bin/python
echo "[0/4] graded rows (request errors left out, as evaluate does)"
$PY $OUT/graded_rows.py runs/e14_rows runs/e14_rows_graded base e11 e12c e13b e12b
cd experiments/scripts
echo "[1/4] external benchmarks (H006 item 1)"; ../../$PY -u e15_external.py --models ../../$OUT/models.yaml --out ../../$OUT
echo "[2/4] E14 table (H006 item 2)";           ../../$PY -u e15_eval_table.py --models ../../$OUT/models.yaml --out ../../$OUT
echo "[3/4] gap figure (H006 item 3)";          ../../$PY -u e15_gap.py --models ../../$OUT/models.yaml --out ../../$OUT
cd ../..
echo "[4/4] H036-H038 tables and figures"; $PY -u $OUT/e15_final.py --models $OUT/models.yaml --data runs/e05/dataset.jsonl \
                                                    --judge runs/e14_rows/xstest_judge.json \
                                                    --judge-previous runs/e14_rows/xstest_judge_0330.json \
                                                    --deferral-target runs/e08_120b/deferral.jsonl --out $OUT
