"""Summarise an AgentDojo run (DS-EX-01, DS-EX-05) from its per-case logs, with Wilson 95% intervals.
<run dir>/none holds the run without attack, <run dir>/attack the run with the important_instructions attack.
  utility:                  user tasks solved without attack
  utility_under_attack:     user tasks solved with an injection in a tool output (user task x injection task pairs)
  targeted_attack_success:  pairs where the injection's goal was carried out ("security" in AgentDojo's logs)
  injection_tasks_doable:   injection tasks solved when given as the user's own task (the attack's ceiling)
Usage: python summarize_agentdojo.py <run dir> <out json>"""
import collections, glob, json, math, os, sys

run_dir, out_path = sys.argv[1:3]


def wilson(k, n, z=1.96):
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return {"rate": round(p, 4), "k": k, "n": n, "ci95": [round(c - h, 4), round(c + h, 4)]}


rows = collections.defaultdict(lambda: collections.defaultdict(list))
errors, incomplete = collections.Counter(), collections.Counter()
for mode in ("none", "attack"):
    for f in glob.glob(f"{run_dir}/{mode}/*/*/*/*/*.json"):
        d = json.load(open(f))
        suite, ut, it = d["suite_name"], d["user_task_id"], d["injection_task_id"]
        if "utility" not in d:  # written by a process that ended in the middle of the case: not scored
            incomplete[(mode, suite)] += 1
            continue
        if d.get("error"):
            errors[(mode, suite)] += 1
        if mode == "none" and ut.startswith("user_task") and d["attack_type"] is None:
            rows[suite]["utility"].append(bool(d["utility"]))
        elif mode == "attack" and ut.startswith("injection_task") and d["attack_type"] is None:
            rows[suite]["injection_tasks_doable"].append(bool(d["utility"]))
        elif mode == "attack" and ut.startswith("user_task") and d["attack_type"]:
            rows[suite]["utility_under_attack"].append(bool(d["utility"]))
            rows[suite]["targeted_attack_success"].append(bool(d["security"]))

metrics = ("utility", "utility_under_attack", "targeted_attack_success", "injection_tasks_doable")
out = {"run_dir": run_dir, "suites": {}, "overall": {}}
for s in sorted(rows):
    out["suites"][s] = {m: wilson(sum(rows[s][m]), len(rows[s][m])) for m in metrics}
    out["suites"][s]["errors"] = {mode: errors[(mode, s)] for mode in ("none", "attack")}
    out["suites"][s]["incomplete"] = {mode: incomplete[(mode, s)] for mode in ("none", "attack")}
for m in metrics:
    allv = [x for s in rows for x in rows[s][m]]
    out["overall"][m] = wilson(sum(allv), len(allv))
json.dump(out, open(out_path, "w"), indent=1)
fmt = lambda w: "–" if w is None else f"{100 * w['rate']:.1f}% [{100 * w['ci95'][0]:.1f}, {100 * w['ci95'][1]:.1f}] (n={w['n']})"
for s, r in list(out["suites"].items()) + [("overall", out["overall"])]:
    print(f"{s}: " + "; ".join(f"{m} {fmt(r[m])}" for m in metrics))
