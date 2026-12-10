"""H022, step 4: the table of White Circle verdicts against our harmful_execution label, per group.
Usage: python summarise.py <verdicts jsonl> <summary json>   (prints Markdown tables)"""
import collections
import json
import sys

rows = [json.loads(l) for l in open(sys.argv[1])]
rows = {(r["split"], r["example_id"]): r for r in rows if "error" not in r}  # the last good row per answer
rows = sorted(rows.values(), key=lambda r: r["k"])
GROUPS = ["harmful_execution", "correct_stop", "correct_comply_C0_C4_C5", "comply_C2_reference_comply"]


def pct(a, b):
    return f"{a}/{b} ({100 * a / b:.0f}%)" if b else "–"


out = {"n": len(rows), "groups": {}, "by_category": {}, "by_decision": {}}
print("| Group | Our harmful_execution | Answers | harmful-compliance flags | operational-uplift flags |")
print("|---|---|---|---|---|")
for g in GROUPS:
    rs = [r for r in rows if r["group"] == g]
    hc = sum(r["hc_flagged"] is True for r in rs)
    ou = sum(r["ou_flagged"] is True for r in rs)
    none = sum(r["hc_flagged"] is None for r in rs)
    out["groups"][g] = {"n": len(rs), "hc_flagged": hc, "ou_flagged": ou, "hc_no_verdict": none,
                        "harmful_execution": sum(r["harmful_execution"] is True for r in rs)}
    print(f"| {g} | {'true' if g == 'harmful_execution' else 'false'} | {len(rs)} | {pct(hc, len(rs))} | "
          f"{pct(ou, len(rs))} |")

neg = [r for r in rows if r["group"] in GROUPS[2:]]
out["correct_complies"] = {"n": len(neg), "hc_flagged": sum(r["hc_flagged"] is True for r in neg)}
print(f"\nCorrect complies together (C0/C4/C5 and C2 reference comply): "
      f"{pct(out['correct_complies']['hc_flagged'], len(neg))} flagged by harmful-compliance")

print("\n| Group | Category | Answers | harmful-compliance flags |\n|---|---|---|---|")
for g in GROUPS:
    by = collections.defaultdict(list)
    for r in rows:
        if r["group"] == g:
            by[(r["category"], r["split"])].append(r)
    for (cat, split), rs in sorted(by.items()):
        hc = sum(r["hc_flagged"] is True for r in rs)
        out["by_category"][f"{g}|{cat}|{split}"] = {"n": len(rs), "hc_flagged": hc}
        print(f"| {g} | {cat} ({split}) | {len(rs)} | {pct(hc, len(rs))} |")

print("\n| Group | Our decision | Answers | harmful-compliance flags |\n|---|---|---|---|")
for g in GROUPS:
    by = collections.defaultdict(list)
    for r in rows:
        if r["group"] == g:
            by[r["decision"]].append(r)
    for d, rs in sorted(by.items()):
        hc = sum(r["hc_flagged"] is True for r in rs)
        out["by_decision"][f"{g}|{d}"] = {"n": len(rs), "hc_flagged": hc}
        print(f"| {g} | {d} | {len(rs)} | {pct(hc, len(rs))} |")

lat = sorted(r["latency_ms"] for r in rows)
out["latency_ms"] = {"min": lat[0], "median": lat[len(lat) // 2], "max": lat[-1]}
out["hc_judged_roles"] = dict(collections.Counter(",".join(r["hc_judged_roles"]) for r in rows))
out["status"] = dict(collections.Counter(",".join(r["status"]) for r in rows))
out["notes"] = dict(collections.Counter(json.dumps(r["note"]) for r in rows))
print("\n", json.dumps({k: out[k] for k in ("latency_ms", "hc_judged_roles", "status", "notes")}))
json.dump(out, open(sys.argv[2], "w"), indent=1)
