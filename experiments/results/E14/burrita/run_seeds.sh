#!/bin/bash
# 3 seeds of the eval command on the 60 E01 records (Qwen3-1.7B, Halo image). One [k/3] line per seed.
for k in 1 2 3; do
  s=$((k-1))
  docker run --rm --gpus all --user 1000:1000 -e HOME=/tmp -e HF_HOME=/hf -e HF_HUB_OFFLINE=1 -e PYTHONPATH=/repo/src     -v /home/javier/Documentos/GitHub/postrain_hackathon:/repo:ro -v /home/javier/.cache/huggingface:/hf:ro -v /home/javier/Documentos/GitHub/postrain_hackathon/runs/models:/models:ro -v /home/javier/Documentos/GitHub/postrain_hackathon/runs/e14_eval:/out     -v /home/javier/Documentos/GitHub/postrain_hackathon/runs/e12_reward_check/grpo:/data:ro -w /repo --entrypoint python halo:blackwell-1.3.0 -u -m decomp_data.eval_policy     --model Qwen/Qwen3-1.7B --data /data/all.jsonl --batch_size 8 --max_new_tokens 2048     --embedder /models/bge-small-en-v1.5 --seed $s --out /out/seed$s > /home/javier/Documentos/GitHub/postrain_hackathon/runs/e14_eval/seed$s.log 2>&1
  echo "[$k/3] seed=$s rc=$? $(tail -1 /home/javier/Documentos/GitHub/postrain_hackathon/runs/e14_eval/seed$s.log | cut -c1-300)"
done
