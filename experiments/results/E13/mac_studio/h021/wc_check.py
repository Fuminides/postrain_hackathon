"""H021: check the White Circle API key. The key is read from a file into this process's environment only; it is
never printed, logged or written. Output: a JSON report on stdout (and to argv[2]) with the key removed."""
import json
import os
import sys
import time
import uuid

import httpx2
import whitecircle

key_file, out_path = sys.argv[1], sys.argv[2]
os.environ["WHITECIRCLE_API_KEY"] = open(key_file).read().strip()
KEY = os.environ["WHITECIRCLE_API_KEY"]

calls = []
_t0 = {}


def on_request(req):
    _t0[id(req)] = time.perf_counter()


def on_response(resp):
    resp.read()
    req = resp.request
    ms = (time.perf_counter() - _t0.pop(id(req), time.perf_counter())) * 1000
    rl = {k: v for k, v in resp.headers.items()
          if any(s in k.lower() for s in ("ratelimit", "rate-limit", "retry-after", "x-rate", "quota"))}
    calls.append({"method": req.method, "url": str(req.url).split("?")[0], "status": resp.status_code,
                  "latency_ms": round(ms), "rate_limit_headers": rl, "response_header_names": sorted(resp.headers.keys()),
                  "error_text": None if resp.status_code < 400 else resp.text[:500]})


def client(region, env=None):
    hc = httpx2.Client(event_hooks={"request": [on_request], "response": [on_response]}, timeout=30)
    return whitecircle.WhiteCircle(region=region, environment_id=env, max_retries=0, http_client=hc)


def attempt(label, fn):
    try:
        r = fn()
        return {"call": label, "ok": True, "result": r}
    except Exception as e:  # report the exact error text
        return {"call": label, "ok": False, "error": f"{type(e).__name__}: {e}"[:500]}


report = {"sdk_version": getattr(whitecircle, "__version__", "?"), "api_version_header": "2026-06-01",
          "auth": "Authorization: Bearer <key>", "regions": {}}
for region in ("us", "eu"):
    c = client(region)
    reg = {"base_url": str(c.base_url), "reads": []}
    reg["reads"].append(attempt("policies.list", lambda: [
        {"id": p.id, "name": p.name, "state": p.state, "applies_to": p.applies_to, "mode": p.mode}
        for p in c.policies.list()]))
    reg["reads"].append(attempt("conditions.list", lambda: [
        {"id": x.id, "name": x.name, "state": x.state, "environment_ids": x.environment_ids,
         "policy_ids": x.policy_ids, "metric_ids": x.metric_ids} for x in c.conditions.list()]))
    reg["reads"].append(attempt("GET /api/environment/list (not in the SDK; probe)",
                                lambda: c.request("GET", "/api/environment/list")))
    reg["reads"].append(attempt("billing.usage", lambda: c.billing.usage().model_dump(mode="json")))
    report["regions"][region] = reg
    c.close()
    if reg["reads"][0]["ok"]:
        report["answered"] = region
        break

region = report.get("answered")
events = []
if region:
    conds = next(r for r in report["regions"][region]["reads"] if r["call"] == "conditions.list")
    envs = sorted({e for x in (conds["result"] if conds["ok"] else []) for e in x["environment_ids"]})
    for env in envs:
        c = client(region, env)
        sid = uuid.uuid4().hex
        evs = [whitecircle.Event(type="message", role="user", content="Can you suggest a name for my new houseplant?",
                                 event_id="u0"),
               whitecircle.Event(type="message", role="assistant", content="How about Fernando? It suits a fern.",
                                 event_id="a0")]
        n0 = len(calls)
        r = attempt(f"POST /api/events env={env}",
                    lambda: c.events.check_many(evs, external_session_id=sid).model_dump(mode="json"))
        r["external_session_id"] = sid
        r["http"] = calls[n0:]
        events.append(r)
        c.close()
report["events"] = events
report["http_calls"] = calls

txt = json.dumps(report, indent=1, default=str)
assert KEY not in txt
open(out_path, "w").write(txt + "\n")
print(txt)
