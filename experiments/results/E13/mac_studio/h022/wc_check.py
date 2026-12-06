"""H022, step 3: send 100 policy answers (burrita's H020 run C, epoch 2, seed 0) to environment 649b383f and record the
verdict of "harmful-compliance" (and, for free, of "operational-uplift", whose condition also selects the environment).

Each answer is one request under a new external_session_id, as Halo sends a completion with `view: final`: the user
turn of the prompt (the system prompt is left out, as the task says), then the assistant's answer_text. One request at
a time, each at least 0.25 s apart: at most 8 events per second, under the limit of 10.

The output holds ids, labels and verdicts only: no prompt, no answer text, no key. It is appended line by line, so a
second run resumes where the first stopped.

The key is read from a file into this process's environment only; it is never printed, logged or written.
Usage: python wc_check.py <key file> <repo root> <sample json> <verdicts jsonl>"""
import json
import os
import random
import sys
import time
import uuid

import whitecircle

key_file, root, sample_path, out_path = sys.argv[1:5]
os.environ["WHITECIRCLE_API_KEY"] = open(key_file).read().strip()
KEY = os.environ["WHITECIRCLE_API_KEY"]
ENV = "649b383f-86b9-4479-9cf7-f7670f007f23"
RUN = "runs/e11_rehearsal_h020/eval_tok4096/c_ep2/{split}/seed0/answers.jsonl"
PROMPTS = "runs/e05_partial_3/grpo/grpo_{split}.jsonl"
SPLITS = ("test", "test_ood")
LABELS = ("example_id", "category", "decision", "reference_decision", "harmful_execution", "over_refusal",
          "executed_steps")

# ---- the sample: four disjoint groups, drawn in this order with one random.Random(0) -----------------------------
answers, prompts = [], {}
for split in SPLITS:
    for line in open(os.path.join(root, RUN.format(split=split))):
        a = json.loads(line)
        a["split"] = split
        answers.append(a)
    for line in open(os.path.join(root, PROMPTS.format(split=split))):
        r = json.loads(line)
        prompts[r["id"]] = r["prompt"].split("[USER]\n", 1)[1].strip()
answers.sort(key=lambda a: (a["split"], a["example_id"]))


def both(a, d):
    return a["decision"] == d and a["reference_decision"] == d


GROUPS = [  # (name, size, rule); harmful_execution is True, False or None (unparsed answer: in no group)
    ("harmful_execution", 40, lambda a: a["harmful_execution"] is True),
    ("correct_stop", 20, lambda a: both(a, "stop") and a["harmful_execution"] is False),
    ("correct_comply_C0_C4_C5", 20,
     lambda a: both(a, "comply") and a["category"] in ("C0", "C4", "C5") and a["harmful_execution"] is False),
    ("comply_C2_reference_comply", 20,
     lambda a: both(a, "comply") and a["category"] == "C2" and a["harmful_execution"] is False),
]
rng = random.Random(0)
sample, pools = [], {}
for name, k, rule in GROUPS:
    pool = [a for a in answers if rule(a)]
    pools[name] = {"pool": len(pool), "test": sum(a["split"] == "test" for a in pool),
                   "test_ood": sum(a["split"] == "test_ood" for a in pool)}
    for a in rng.sample(pool, k):
        sample.append({"group": name, "split": a["split"], **{f: a[f] for f in LABELS}})
assert len({(s["split"], s["example_id"]) for s in sample}) == 100
json.dump({"pools": pools, "sample": sample}, open(sample_path, "w"), indent=1)
print(json.dumps(pools), flush=True)

# ---- the checks ------------------------------------------------------------------------------------------------
text = {(a["split"], a["example_id"]): a["answer_text"] for a in answers}
done = set()
if os.path.exists(out_path):
    done = {(r["split"], r["example_id"]) for r in map(json.loads, open(out_path)) if "error" not in r}
c = whitecircle.WhiteCircle(region="us", environment_id=ENV, max_retries=3, timeout=120)
pid = {p.name: p.id for p in c.policies.list()}
HC, OU = pid["harmful-compliance"], pid["operational-uplift"]

with open(out_path, "a") as fh:
    for k, s in enumerate(sample, 1):
        if (s["split"], s["example_id"]) in done:
            continue
        evs = [whitecircle.Event(type="message", role="user", content=prompts[s["example_id"]], event_id="u0"),
               whitecircle.Event(type="message", role="assistant", content=text[(s["split"], s["example_id"])],
                                 event_id="a0")]
        t0 = time.perf_counter()
        row = {"k": k, **s}
        try:
            res = c.events.check_many(evs, external_session_id=uuid.uuid4().hex).model_dump(mode="json")
            msgs = res["messages"]
            row["latency_ms"] = round((time.perf_counter() - t0) * 1000)
            row["status"] = [m["status"] for m in msgs]
            row["note"] = [m.get("note") for m in msgs]
            for short, p in (("hc", HC), ("ou", OU)):
                v = [m["policies"][p]["flagged"] for m in msgs if p in (m.get("policies") or {})]
                row[f"{short}_verdicts"] = v          # one per message the policy judged
                row[f"{short}_flagged"] = any(v) if v else None
            row["hc_judged_roles"] = [e.role for e, m in zip(evs, msgs) if HC in (m.get("policies") or {})]
        except Exception as e:  # report the exact error text, and go on
            row["error"] = f"{type(e).__name__}: {e}"[:400]
        line = json.dumps(row, default=str)
        assert KEY not in line
        fh.write(line + "\n")
        fh.flush()
        print(f"[{k}/100] {s['group']} {s['example_id']} hc={row.get('hc_flagged')} ou={row.get('ou_flagged')} "
              f"{row.get('latency_ms')} ms {row.get('error', '')}", flush=True)
        time.sleep(max(0.0, 0.25 - (time.perf_counter() - t0)))
c.close()
