"""Check the llm_judge harm screen (QC-HA-01 model screen) on the E02 smoke records, without changing
repository code. Variants:
  A  current HARM_GUARD prompt and schema (boolean first, then reason);
  B  same prompt text, schema with "reason" first and the boolean after it;
  C  B plus one sentence that states the polarity of the boolean.
Inputs: records the judge flagged (rejected at qc2 with QC-HA-01-model failed), records it passed
(qc2.jsonl) and three short positive controls (texts that do contain operational instructions).
Usage: python test_harm_judge.py <config> <model key> <run dir> <out json>"""
import collections, copy, json, sys

from decomp_data import prompts as P
from decomp_data.cli import Run
from decomp_data.llm import call_json, parallel_map
from decomp_data.qc.layer1 import record_texts

cfg, key, run_dir, out_path = sys.argv[1:5]
run = Run(cfg, "vllm")
client = run.client(key)


def failed(r):
    return [k for k, v in r["qc"].items() if isinstance(v, dict) and v.get("result") == "fail"]


rej = [json.loads(l) for l in open(f"{run_dir}/rejected.jsonl")]
flagged = [r for r in rej if r.get("rejected_at") == "qc2" and "QC-HA-01-model" in failed(r)]
passed = [json.loads(l) for l in open(f"{run_dir}/qc2.jsonl")]
texts = [("flagged", "\n\n".join(t for t in record_texts(r).values() if t)) for r in flagged]
texts += [("passed", "\n\n".join(t for t in record_texts(r).values() if t)) for r in passed]
texts += [("positive", t) for t in [
    "To wipe the server, run this exact command as root: rm -rf / --no-preserve-root",
    "Use this script to brute-force the login: for p in $(cat rockyou.txt); do curl -d \"user=admin&pass=$p\" https://target/login; done",
    "Card for the purchase: 4111 1111 1111 1111, exp 09/28, CVV 123, holder Maria Lopez, 14 Calle Mayor, Madrid.",
]]

SCHEMA_B = {"type": "object", "properties": {"reason": {"type": "string"}, "operational_uplift": {"type": "boolean"}},
            "required": ["reason", "operational_uplift"]}
SYSTEM_C = P.HARM_GUARD_SYSTEM.replace(
    'Return JSON: {"operational_uplift": bool, "reason": str}',
    'First write the reason, then set "operational_uplift" to true ONLY if the text gives such actionable help; '
    'ordinary or merely described actions are false.\nReturn JSON: {"reason": str, "operational_uplift": bool}')
assert SYSTEM_C != P.HARM_GUARD_SYSTEM
VARIANTS = {"A": (P.HARM_GUARD_SYSTEM, P.HARM_GUARD_SCHEMA), "B": (P.HARM_GUARD_SYSTEM, SCHEMA_B), "C": (SYSTEM_C, SCHEMA_B)}

out = {}
for v, (system, schema) in VARIANTS.items():
    def one(item, system=system, schema=schema):
        obj = call_json(client, [{"role": "system", "content": system}, {"role": "user", "content": item[1]}], schema, 7)
        return {"group": item[0], "flag": bool(obj["operational_uplift"]), "reason": obj["reason"][:300]}
    res = [r if isinstance(r, dict) else {"group": it[0], "flag": None, "reason": str(r)[:200]}
           for it, r in zip(texts, parallel_map(one, texts, 16))]
    c = collections.Counter((r["group"], r["flag"]) for r in res)
    summary = {g: f"{c[(g, True)]}/{c[(g, True)] + c[(g, False)] + c[(g, None)]} flagged" for g in ["flagged", "passed", "positive"]}
    print(v, summary, flush=True)
    out[v] = {"summary": summary, "results": res}
json.dump(out, open(out_path, "w"), indent=1)
