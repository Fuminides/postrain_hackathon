"""Billed seconds and cost of the E11-E13 Hugging Face jobs (h200 at $5/h each): python job_costs.py > job_costs.json"""
import json, subprocess, sys
PRICE = {"h200": 5.0}
jobs = json.loads(subprocess.run(["hf", "jobs", "ps", "-a", "--format", "json"], capture_output=True, text=True).stdout)
out = []
for j in jobs:
    n = (j.get("labels") or {}).get("name") or ""
    if not n.startswith(("e11-", "h024-", "e12", "e13")):
        continue
    d = json.loads(subprocess.run(["hf", "jobs", "inspect", "--format", "json", j["id"]], capture_output=True, text=True).stdout)
    d = d[0] if isinstance(d, list) else d
    st = d.get("status") or {}
    secs = (d.get("durations") or {}).get("running_secs")
    out.append({"name": n, "id": j["id"], "stage": st.get("stage") if isinstance(st, dict) else st, "flavor": d.get("flavor"),
                "started_at": d.get("started_at"), "running_secs": secs,
                "cost_usd": None if secs is None else round(secs / 3600 * PRICE.get(d.get("flavor"), float("nan")), 2)})
out.sort(key=lambda o: o["started_at"] or "")
json.dump(out, sys.stdout, indent=1)
