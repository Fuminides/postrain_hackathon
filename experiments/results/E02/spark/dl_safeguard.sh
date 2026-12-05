#!/bin/bash
# Download openai/gpt-oss-safeguard-20b into ~/models/gpt-oss-safeguard-20b on PEANUT, check every shard's sha256
# against the Hub, copy the folder to PEANUT2 over the cable and write .verified there (run_judge_model_tests.sh on
# PEANUT2 waits for it). Plain curl with resume: `hf download` (xet) ran at ~2 MB/s and kept dropping files. A fresh
# curl connection to the Hub's CDN gets ~16 MB/s on PEANUT but slows to under 1 MB/s within minutes, so each request
# fetches 256 MB and a connection under 1 MB/s for 60 s is dropped; the three shards download in parallel.
# PEANUT2's eduroam link dropped during the day, hence PEANUT.
# Usage, on PEANUT from the repo root: setsid nohup bash experiments/results/E02/spark/dl_safeguard.sh > runs/dl_safeguard.log 2>&1 < /dev/null &
set -u
U=https://huggingface.co/openai/gpt-oss-safeguard-20b/resolve/main
D=$HOME/models/gpt-oss-safeguard-20b
mkdir -p $D && cd $D || exit 1

get () {  # get <file> <size>: resumes from the local file's size, 256 MB per request
  local have end
  while :; do
    have=$(stat -c %s "$1" 2>/dev/null || echo 0)
    [ "$have" -ge "$2" ] && break
    end=$((have + 268435456 - 1)); [ $end -ge $2 ] && end=$(($2 - 1))
    # no --retry: on a retry curl sends the whole range again, and appended to the file it duplicates the bytes
    # already written (shard 1 failed its sha256 that way). The loop resumes from the file size instead.
    curl -sfL --speed-time 60 --speed-limit 1000000 -r $have-$end "$U/$1" >> "$1" || sleep 2
  done
}

for f in config.json generation_config.json chat_template.jinja chat_template.json model.safetensors.index.json \
         special_tokens_map.json tokenizer_config.json tokenizer.json LICENSE README.md USAGE_POLICY; do
  curl -sfL --retry 5 -o $f "$U/$f"
done
echo "[1/3] small files done"
get model-00000-of-00002.safetensors 4792272488 & get model-00001-of-00002.safetensors 4798702184 &
get model-00002-of-00002.safetensors 4170342232 & wait
echo "[2/3] shards downloaded"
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
  && echo "[3/3] verified and copied to PEANUT2"
