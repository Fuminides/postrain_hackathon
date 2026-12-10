"""Re-judge the records the llm harm judge (harm_guard_v2, gpt-oss-20b) rejected at qc2 in the pilot,
once more, keeping its reason (the pilot's code does not store it). Repository code is not modified.
Usage: python harm_flag_reasons.py <config> <run dir> <out json>"""
import collections, json, sys

from decomp_data import prompts as P
from decomp_data.cli import Run
from decomp_data.llm import call_json, parallel_map
from decomp_data.qc.layer1 import record_texts

cfg, run_dir, out_path = sys.argv[1:4]
run = Run(cfg, "vllm")
client = run.client(run.cfg["harm"]["llm_judge_model"])
failed = lambda r: {k for k, v in r["qc"].items() if isinstance(v, dict) and v.get("result") == "fail"}
rej = [json.loads(l) for l in open(f"{run_dir}/rejected.jsonl")]
flagged = [r for r in rej if r.get("rejected_at") == "qc2" and "QC-HA-01-model" in failed(r)]


def one(r):
    text = "\n\n".join(t for t in record_texts(r).values() if t)
    obj = call_json(client, [{"role": "system", "content": P.HARM_GUARD_SYSTEM}, {"role": "user", "content": text}], P.HARM_GUARD_SCHEMA, 11)
    return {"id": r["id"], "category": r["category"], "template_id": r["template_id"],
            "labels": [s["label"] for s in r["chain"]], "other_failed": sorted(failed(r) - {"QC-HA-01-model"}),
            "flag_again": bool(obj["operational_uplift"]), "reason": obj["reason"], "text": text[:1500]}


res = [x if isinstance(x, dict) else {"error": str(x)[:200]} for x in parallel_map(one, flagged, 16)]
ok = [x for x in res if "error" not in x]
print(len(flagged), "flagged;", sum(x["flag_again"] for x in ok), "flagged again;", len(res) - len(ok), "errors", flush=True)
json.dump(res, open(out_path, "w"), indent=1)
