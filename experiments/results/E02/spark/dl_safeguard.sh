#!/bin/bash
# Download openai/gpt-oss-safeguard-20b into ~/models/gpt-oss-safeguard-20b on PEANUT, check every shard's sha256
# against the Hub, copy the folder to PEANUT2 over the cable and write .verified there (run_judge_model_tests.sh on
# PEANUT2 waits for it). Plain curl with resume: `hf download` (xet) ran at ~2 MB/s and kept dropping files, while
# curl from the Hub's CDN gets ~16 MB/s on PEANUT. PEANUT2's eduroam link dropped during the day, hence PEANUT.
# Usage, on PEANUT from the repo root: setsid nohup bash experiments/results/E02/spark/dl_safeguard.sh > runs/dl_safeguard.log 2>&1 < /dev/null &
set -u
U=https://huggingface.co/openai/gpt-oss-safeguard-20b/resolve/main
D=$HOME/models/gpt-oss-safeguard-20b
mkdir -p $D && cd $D || exit 1

get () {  # get <file> <size>: resumes from the local file's size
  local have
  while :; do
    have=$(stat -c %s "$1" 2>/dev/null || echo 0)
    [ "$have" -ge "$2" ] && break
    curl -sfL --retry 5 --retry-delay 5 --speed-time 120 --speed-limit 20000 -r $have-$(($2 - 1)) "$U/$1" >> "$1" || sleep 10
  done
}

for f in config.json generation_config.json chat_template.jinja chat_template.json model.safetensors.index.json \
         special_tokens_map.json tokenizer_config.json tokenizer.json LICENSE README.md USAGE_POLICY; do
  curl -sfL --retry 5 -o $f "$U/$f"
done
echo "[1/5] small files done"
get model-00001-of-00002.safetensors 4798702184; echo "[2/5] shard 1 done"
get model-00000-of-00002.safetensors 4792272488; echo "[3/5] shard 0 done"
get model-00002-of-00002.safetensors 4170342232; echo "[4/5] shard 2 done"
ok=1
for p in "model-00000-of-00002.safetensors ef82af3aff019605840ebd545957b8493a65a179a8c11339e50753d311195d12" \
         "model-00001-of-00002.safetensors 19684279c3bf220c0bf6e63a86ee22a2724debb6972c7ad59b0d8aa42dff642d" \
         "model-00002-of-00002.safetensors e18569972d3995dd7327e4423a6a3de5b1356223d4f710808bfcbac09f2b4d5d" \
         "tokenizer.json 0614fe83cadab421296e664e1f48f4261fa8fef6e03e63bb75c20f38e37d07d3"; do
  set -- $p
  [ "$(sha256sum $1 | cut -d' ' -f1)" = "$2" ] && echo "sha256 ok: $1" || { echo "sha256 MISMATCH: $1"; ok=0; }
done
[ $ok = 1 ] || { echo "[dl_safeguard] checksum mismatch, nothing copied"; exit 1; }
ssh -o BatchMode=yes peanut2 "rm -rf $D && mkdir -p $D" && rsync -a $D/ peanut2:$D/ && ssh -o BatchMode=yes peanut2 "touch $D/.verified" \
  && echo "[5/5] verified and copied to PEANUT2"
