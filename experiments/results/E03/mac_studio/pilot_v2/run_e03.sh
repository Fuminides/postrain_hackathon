#!/usr/bin/env bash
# E03 on pilot_v2 (hand-off task H008): the four dataset-only stages, then the facts script.
# Run from the repository root: bash experiments/results/E03/mac_studio/pilot_v2/run_e03.sh
set -euo pipefail
CFG=runs/pilot_v2/config_used.yaml
OUT=experiments/results/E03/mac_studio/pilot_v2
k=0; N=5
for stage in calibration sensitivity audit report; do
  t0=$(date +%s)
  .venv/bin/decomp-data "$stage" --config "$CFG"
  k=$((k+1)); echo "[$k/$N] stage=$stage secs=$(( $(date +%s) - t0 ))"
done
t0=$(date +%s)
.venv/bin/python experiments/scripts/pilot_summary.py --run runs/pilot_v2 --out "$OUT"
echo "[5/$N] stage=pilot_summary secs=$(( $(date +%s) - t0 ))"
