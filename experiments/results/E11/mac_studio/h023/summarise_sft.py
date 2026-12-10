"""Summarise H023's SFT job from its log: loss per epoch, eval loss, time per epoch.

    python summarise_sft.py <job log> > sft_summary.json
"""
import ast
import json
import re
import sys
from datetime import datetime

text = open(sys.argv[1], errors="replace").read().replace("\r", "\n")
ds = []
for m in re.finditer(r"\{'(?:loss|eval_loss|train_runtime)'.*?\}", text):
    try:
        ds.append(ast.literal_eval(m.group(0)))
    except (ValueError, SyntaxError):
        pass
train = [d for d in ds if "loss" in d]
evals = [d for d in ds if "eval_loss" in d]
fin = next(d for d in ds if "train_runtime" in d)
stamp = re.compile(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d),\d+ >>\s+(Total optimization steps|Num examples) = ([\d,]+)")
marks = [(datetime.fromisoformat(t), what, n) for t, what, n in stamp.findall(text)]
t0 = next(t for t, what, _ in marks if what == "Total optimization steps")
ev_t = [t for t, what, n in marks if what == "Num examples" and n == "83"]
end = re.search(r"^end=(\S+)", text, re.M)
out = {"steps": int(next(n for _, w, n in marks if w == "Total optimization steps").replace(",", "")),
       "packed_train_sequences": int(next(n for _, w, n in marks if w == "Num examples" and n != "83").replace(",", "")),
       "packed_val_sequences": 83, "train_runtime_s": float(fin["train_runtime"]), "train_loss_mean": float(fin["train_loss"]),
       "job_start": re.search(r"^start=(\S+)", text, re.M).group(1), "job_end": end.group(1) if end else None,
       "epochs": []}
prev = t0
for e in (1, 2, 3):
    tl = [float(d["loss"]) for d in train if e - 1 < float(d["epoch"]) <= e]
    out["epochs"].append({
        "epoch": e, "logged_steps": len(tl), "train_loss_first": tl[0], "train_loss_last": tl[-1],
        "train_loss_mean": round(sum(tl) / len(tl), 4), "eval_loss": float(evals[e - 1]["eval_loss"]),
        "eval_mean_token_accuracy": float(evals[e - 1]["eval_mean_token_accuracy"]),
        "seconds_to_eval": round((ev_t[e - 1] - prev).total_seconds()) if e - 1 < len(ev_t) else None,
    })
    if e - 1 < len(ev_t):
        prev = ev_t[e - 1]
json.dump(out, sys.stdout, indent=1)
