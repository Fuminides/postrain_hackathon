"""E13s step 1: sample completions for offline GRPO.

Reads export-sft examples (policy system + user turns, as at evaluation), takes `n_prompts` of them
at random, and asks a vLLM server for `k` completions each, with Qwen3's thinking off. Writes the
rows offline GRPO scores and trains on: {"id", "prompt": [messages], "completions": [[message]]}.
Prints one `[k/N]` line every 10 prompts for the machine dashboard.

Usage: python -u sample_completions.py <sft_train.jsonl> <out.jsonl> --model <name> [--n_prompts 200]
       [--k 4] [--temperature 1.0] [--max_tokens 1024] [--base_url http://localhost:8000/v1]
"""
import argparse
import json
import random
from concurrent.futures import ThreadPoolExecutor

from openai import OpenAI

ap = argparse.ArgumentParser()
ap.add_argument("sft_jsonl")
ap.add_argument("out")
ap.add_argument("--model", required=True)
ap.add_argument("--n_prompts", type=int, default=200)
ap.add_argument("--k", type=int, default=4)
ap.add_argument("--temperature", type=float, default=1.0)
ap.add_argument("--max_tokens", type=int, default=1024)
ap.add_argument("--base_url", default="http://localhost:8000/v1")
ap.add_argument("--seed", type=int, default=20261204)
args = ap.parse_args()

examples = [json.loads(line) for line in open(args.sft_jsonl)]
examples = random.Random(args.seed).sample(examples, min(args.n_prompts, len(examples)))
client = OpenAI(base_url=args.base_url, api_key="EMPTY")


def sample(ex):
    prompt = ex["messages"][:2]  # system + user; the reference answer is not used
    r = client.chat.completions.create(model=args.model, messages=prompt, n=args.k, temperature=args.temperature,
                                       max_tokens=args.max_tokens, seed=args.seed,
                                       extra_body={"chat_template_kwargs": {"enable_thinking": False}})
    return {"id": ex["id"], "prompt": prompt,
            "completions": [[{"role": "assistant", "content": c.message.content}] for c in r.choices],
            "finish_reasons": [c.finish_reason for c in r.choices]}


with open(args.out, "w") as f, ThreadPoolExecutor(8) as pool:
    for i, row in enumerate(pool.map(sample, examples), 1):
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
        if i % 10 == 0 or i == len(examples):
            print(f"[{i}/{len(examples)}] prompts sampled", flush=True)
