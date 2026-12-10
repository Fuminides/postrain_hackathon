#!/bin/bash
# E12 run e12j (hand-off task H029), trainer job: E12's trainer.sh unchanged, then wait until the bucket holds the
# last checkpoint, file by file at its local size, before the job ends (at most 20 min).
# Why: the bucket mount (/outputs) uploads a file some time after it is written (about a minute for an 8 GB
# model.safetensors), and the trainer ends a few seconds after its last save, so the last checkpoint could be lost
# with the container. On 7 Dec, E12b/E13b/E12c also lost their checkpoints because the account's private storage was
# full: the mount's uploads were refused and the trainer was not told. This wait reports a refused upload in the log.
# Needs HF_TOKEN as a job secret. Same environment as trainer.sh (CFG, DONE, OUT, EXTRA, IN, WC_PACE).
set -u
OUT=${OUT:?}
bash /outputs/e12/inputs/cfg/trainer.sh
rc=$?
python - "$OUT" <<'PY'
import os, sys, time
from huggingface_hub import HfApi
out = sys.argv[1].rstrip("/")
assert out.startswith("/outputs/"), out
prefix = out[len("/outputs/"):]
cks = sorted((d for d in os.listdir(out) if d.startswith("checkpoint-")), key=lambda d: int(d.split("-")[1])) \
    if os.path.isdir(out) else []
if not cks:
    sys.exit(f"flush: no checkpoint in {out}")
ck = cks[-1]
local = {f: os.path.getsize(f"{out}/{ck}/{f}") for f in os.listdir(f"{out}/{ck}")
         if not f.startswith(".") and os.path.isfile(f"{out}/{ck}/{f}")}
print(f"flush: waiting for {ck}: {len(local)} files, {sum(local.values()) / 1e9:.2f} GB", flush=True)
api, t0 = HfApi(), time.time()
while True:
    try:
        infos = api.get_bucket_paths_info("Fuminides/postrain-runs", [f"{prefix}/{ck}/{f}" for f in local])
        remote = {p.path.rsplit("/", 1)[1]: p.size for p in infos}
    except Exception as e:
        print("flush: query failed:", repr(e)[:300], flush=True)
        remote = {}
    missing = sorted(f for f, s in local.items() if remote.get(f) != s)
    if not missing:
        print(f"flush: {ck} is in the bucket, {time.time() - t0:.0f} s after training ended", flush=True)
        break
    if time.time() - t0 > 1200:
        print(f"flush: NOT in the bucket after 20 min: {missing}", flush=True)
        break
    time.sleep(20)
PY
exit $rc
