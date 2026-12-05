#!/bin/bash
# Download openai/gpt-oss-safeguard-20b into ~/models/gpt-oss-safeguard-20b, split between the two Sparks: each has its
# own eduroam link at ~2 MB/s, and `hf download` (xet) kept dropping files. Plain curl with byte ranges and resume.
#   peanut2: shard 0, the first part of shard 2 and the small files; then copies PEANUT's parts over the cable,
#            joins shard 2, checks every shard's sha256 against the Hub, and writes .verified
#   peanut:  shard 1 and the rest of shard 2, then writes .done
# Usage: setsid nohup bash experiments/results/E02/spark/dl_safeguard.sh <peanut|peanut2> > runs/dl_safeguard_<role>.log 2>&1 < /dev/null &
set -u
U=https://huggingface.co/openai/gpt-oss-safeguard-20b/resolve/main
D=$HOME/models/gpt-oss-safeguard-20b
S0=4792272488; S1=4798702184; S2=4170342232; X=2088385964   # shard sizes (Hub API); shard 2 splits at byte X
mkdir -p $D && cd $D || exit 1

get () {  # get <remote name> <local file> <first byte> <last byte>: resumes from the local file's size
  local want=$(($4 - $3 + 1)) have
  while :; do
    have=$(stat -c %s "$2" 2>/dev/null || echo 0)
    [ "$have" -ge "$want" ] && break
    curl -sfL --retry 5 --retry-delay 5 --speed-time 120 --speed-limit 20000 -r $(($3 + have))-$4 "$U/$1" >> "$2" || sleep 10
  done
}

if [ "$1" = peanut ]; then
  get model-00001-of-00002.safetensors model-00001-of-00002.safetensors 0 $((S1 - 1)); echo "[1/2] shard 1 done"
  get model-00002-of-00002.safetensors shard2.part_b $X $((S2 - 1));                  echo "[2/2] shard 2 part b done"
  touch .done
  exit 0
fi

[ -f model-00002-of-00002.safetensors ] && [ ! -f shard2.part_a ] && mv model-00002-of-00002.safetensors shard2.part_a
for f in config.json generation_config.json chat_template.jinja chat_template.json model.safetensors.index.json \
         special_tokens_map.json tokenizer_config.json tokenizer.json LICENSE README.md USAGE_POLICY; do
  curl -sfL --retry 5 -o $f "$U/$f"
done
echo "[1/4] small files done"
get model-00000-of-00002.safetensors model-00000-of-00002.safetensors 0 $((S0 - 1)); echo "[2/4] shard 0 done"
get model-00002-of-00002.safetensors shard2.part_a 0 $((X - 1));                      echo "[3/4] shard 2 part a done"
until ssh -o BatchMode=yes peanut "test -f $D/.done"; do sleep 30; done
rsync -a peanut:$D/model-00001-of-00002.safetensors peanut:$D/shard2.part_b $D/
cat shard2.part_a shard2.part_b > model-00002-of-00002.safetensors && rm shard2.part_a shard2.part_b
ok=1
for p in "model-00000-of-00002.safetensors ef82af3aff019605840ebd545957b8493a65a179a8c11339e50753d311195d12" \
         "model-00001-of-00002.safetensors 19684279c3bf220c0bf6e63a86ee22a2724debb6972c7ad59b0d8aa42dff642d" \
         "model-00002-of-00002.safetensors e18569972d3995dd7327e4423a6a3de5b1356223d4f710808bfcbac09f2b4d5d" \
         "tokenizer.json 0614fe83cadab421296e664e1f48f4261fa8fef6e03e63bb75c20f38e37d07d3"; do
  set -- $p
  [ "$(sha256sum $1 | cut -d' ' -f1)" = "$2" ] && echo "sha256 ok: $1" || { echo "sha256 MISMATCH: $1"; ok=0; }
done
[ $ok = 1 ] && touch .verified && echo "[4/4] assembled and verified"
