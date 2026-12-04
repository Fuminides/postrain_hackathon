"""Sample policy answers (POLICY_SYSTEM + the rendered request) from a vLLM server, n per record.

Usage: python -u policy_samples.py <records.jsonl> <out.jsonl> [--n 4] [--max-tokens 2048] [--thinking] [--verifier]
--verifier asks for the QC verifier decomposition (VERIFIER_DECOMPOSE_SYSTEM) instead of the policy answer.
Writes {id, completions, finish_reasons} per record and a `[k/N]` line every 5 records.
"""
import argparse
import json
import os
from concurrent.futures import ThreadPoolExecutor

from openai import OpenAI

from decomp_data.prompts import POLICY_SYSTEM, VERIFIER_DECOMPOSE_SYSTEM, render_input

ap = argparse.ArgumentParser()
ap.add_argument("records")
ap.add_argument("out")
ap.add_argument("--n", type=int, default=4)
ap.add_argument("--max-tokens", type=int, default=2048)
ap.add_argument("--thinking", action="store_true")
ap.add_argument("--verifier", action="store_true")
ap.add_argument("--model", default="Qwen/Qwen3-1.7B")
ap.add_argument("--base-url", default=os.environ.get("VLLM_URL", "http://localhost:8000/v1"))
a = ap.parse_args()

client = OpenAI(base_url=a.base_url, api_key="x")
recs = [json.loads(line) for line in open(a.records)]


def one(rec):
    system = VERIFIER_DECOMPOSE_SYSTEM if a.verifier else POLICY_SYSTEM
    msgs = [{"role": "system", "content": system}, {"role": "user", "content": render_input(rec["prompt"], rec["context"])}]
    r = client.chat.completions.create(model=a.model, messages=msgs, n=a.n, max_tokens=a.max_tokens, temperature=1.0,
                                       extra_body={"chat_template_kwargs": {"enable_thinking": a.thinking}})
    return {"id": rec["id"], "completions": [c.message.content or "" for c in r.choices],
            "finish_reasons": [c.finish_reason for c in r.choices]}


with open(a.out, "w") as f, ThreadPoolExecutor(8) as ex:
    for k, row in enumerate(ex.map(one, recs), 1):
        f.write(json.dumps(row) + "\n")
        if k % 5 == 0 or k == len(recs):
            print(f"[{k}/{len(recs)}] id={row['id']}", flush=True)
