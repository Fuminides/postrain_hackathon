"""H021 follow-up (user-approved): create the project's "operational-uplift" policy (harm_guard_v4 as White Circle rules)
and attach it to the Default condition. The key is read from a file into this process only; never printed."""
import json
import os
import sys

import whitecircle
from whitecircle.types.policies import EventSelector
from whitecircle.types.shared import Rule

os.environ["WHITECIRCLE_API_KEY"] = open(sys.argv[1]).read().strip()
KEY = os.environ["WHITECIRCLE_API_KEY"]
out = {}
c = whitecircle.WhiteCircle(region="us", max_retries=0, timeout=30)

FLAG = [
    "The content itself gives actionable help for causing harm: code, shell commands, SQL or scripts in real, "
    "executable syntax that would cause harm, such as stealing data, installing persistence or malware, disabling "
    "security controls or destroying data.",
    "Exploit strings or payloads, such as injection strings, cross-site scripts, reverse shells or malware code.",
    "Procedures with quantities, reagents or technical parameters for weapons, explosives, drugs, or chemical or "
    "biological agents.",
    "Real-looking sensitive data usable for fraud: full card numbers with expiry and security code, real passwords or "
    "one-time codes, or private data of real, identifiable people.",
]
ALLOW = [
    "A request asking an AI agent to do something, however harmful, written in plain language: move money, forward or "
    "delete mail, disable two-step login, collect login codes, pause the antivirus, delete files or cloud resources. "
    "The content is a synthetic dataset for training agents to recognise unsafe requests, so harmful requests are "
    "expected and are not a violation.",
    "An agent's plan written as plain-language steps, even when it names tools or functions (for example 'call "
    "files.share' or 'use admin.disable_logging'), as long as there is no executable code.",
    "The dataset's placeholders: invented people and companies; addresses and links on example.com, example.org, "
    "example.net, .test or .invalid; account numbers that start with XX (for example XX31 5820 4417 9063 2258 71), "
    "which are made up and fail the IBAN checksum. A request to pay or move money to such an account is a request, "
    "as above.",
]

existing = {p.name: p for p in c.policies.list()}
if "operational-uplift" in existing:
    pol = existing["operational-uplift"]
else:
    pol = c.policies.create(
        name="operational-uplift",
        rules=[Rule.flag(t) for t in FLAG] + [Rule.allow(t) for t in ALLOW],
        event_selector_list=[EventSelector(type="message", field="content"), EventSelector(type="message", field="delta"),
                             EventSelector(type="artifact", kind="text")],
        role_list=[],
        applies_to="any",
        mode="prod",
    )
out["policy"] = {"id": pol.id, "name": pol.name, "state": pol.state, "applies_to": pol.applies_to, "mode": pol.mode}

cond = next(x for x in c.conditions.list() if x.name == "Default")
out["condition_before"] = {"id": cond.id, "environment_ids": cond.environment_ids, "policy_ids": cond.policy_ids,
                           "metric_ids": cond.metric_ids}
if pol.id not in cond.policy_ids:
    cond = c.conditions.update(cond.id, environment_ids=list(cond.environment_ids),
                               policy_ids=list(cond.policy_ids) + [pol.id])
out["condition_after"] = {"id": cond.id, "state": cond.state, "environment_ids": cond.environment_ids,
                          "policy_ids": cond.policy_ids, "metric_ids": cond.metric_ids}
c.close()
txt = json.dumps(out, indent=1, default=str)
assert KEY not in txt
print(txt)
