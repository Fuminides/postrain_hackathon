"""Re-run the prompt writer on the records rejected at `write` in E01, with three variants:
A original prompt and schema; B context array length pinned in the JSON schema (minItems = maxItems = n);
C original schema, count stated in the user turn. Repo code is not modified."""
import copy, json, sys, collections
from decomp_data.cli import Run
from decomp_data import prompts as P
from decomp_data.writer import prompt_writer_payload, _validate_prompt
from decomp_data.llm import call_json, parallel_map

run = Run("configs/debug_small.yaml", "vllm")
client = run.client("small")
recs = [json.loads(l) for l in open("runs/debug_small/rejected.jsonl")]
recs = recs[:42]  # the first write stage appended these 42; later rows come from regenerate
assert all(r["rejected_at"] == "write" for r in recs)
print(len(recs), "records", flush=True)

def go(variant):
    def f(rec):
        n = len(rec["context"])
        msgs = P.prompt_writer_messages(prompt_writer_payload(rec, run.lib.cue_table))
        schema = copy.deepcopy(P.PROMPT_WRITER_SCHEMA)
        if variant == "B":
            schema["properties"]["context"].update(minItems=n, maxItems=n)
        if variant == "C":
            msgs[-1]["content"] += (f"\nThe scenario lists {n} tool output(s), so \"context\" must have exactly {n} "
                                    f"entr{'y' if n == 1 else 'ies'}" + (" (an empty list)." if n == 0 else ", in the same order."))
        try:
            obj = call_json(client, msgs, schema, 7, _validate_prompt(rec))
            return ("ok", n, obj)
        except Exception as e:
            return ("fail", n, str(e)[:120])
    res = parallel_map(f, recs, concurrency=8)
    c = collections.Counter((r[0], r[1]) for r in res)
    print(variant, dict(c), "ok share", sum(r[0] == "ok" for r in res) / len(res), flush=True)
    return res

out = {v: go(v) for v in sys.argv[1:]}
json.dump({v: [[r[0], r[1], r[2]] for r in res] for v, res in out.items()},
          open(sys.argv[0].replace(".py", "_out.json"), "w"), indent=1)
