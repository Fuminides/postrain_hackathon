#!/bin/bash
# A dataset from the E05 chunks done so far, for the early SFT rehearsal (NOTES, "early-SFT-rehearsal plan"), 6 Dec.
# It runs merge, targets and finalqc, as E05's main does at the end, into runs/e05_partial_<N> (N = chunks used),
# with links to the done chunks, so the live E05 folder is only read. Neither stage calls the model servers
# (targets and finalqc use the embedder only), so it runs beside E05.
# Usage, from the repo root: bash experiments/results/E05/spark/build_partial.sh
set -e
PY=/home/fumanal/micromamba/envs/gpu-lab/bin/python
R=experiments/results/E05/spark
SRC=runs/e05/chunks
N=$(ls -d $SRC/c*/DONE 2>/dev/null | wc -l)
OUT=runs/e05_partial_$N
[ -e $OUT ] && { echo "[partial] $OUT exists"; exit 1; }
mkdir -p $OUT/chunks
for d in $SRC/c*/; do [ -e $d/DONE ] && ln -s $(realpath $d) $OUT/chunks/$(basename $d); done
sed "s#^out_dir: runs/e05\$#out_dir: $OUT#" $R/e05_spark.yaml > $OUT/config.yaml
grep -q "^out_dir: $OUT\$" $OUT/config.yaml
cp runs/e05/skeletons.jsonl $OUT/ 2>/dev/null || true
export OMP_NUM_THREADS=4
$PY -u $R/chunks.py merge $OUT/config.yaml
mkdir -p $OUT/logs
for st in targets finalqc; do
  $PY -u -m decomp_data.cli $st --config $OUT/config.yaml > $OUT/logs/$st.log 2>&1 || { echo "[partial] $st failed:"; tail -5 $OUT/logs/$st.log; exit 1; }
  echo "[partial] $st: $(tail -1 $OUT/logs/$st.log | cut -c1-150)"
done
echo "[partial] $N chunks -> $OUT: $(wc -l < $OUT/dataset.jsonl) records in dataset.jsonl"
