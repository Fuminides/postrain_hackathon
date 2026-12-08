# H039: the judges' rerun of the Halo eval command, on Modal H200

Hand-off task H039 (`experiments/handoff/spark.md` on exp/spark), run on 8 Dec 2026 from the Mac, after the user's go in
this session for the Modal spend (at most $30), the Modal secret and the Hub upload.

## What ran

- Checkout: `runs/h039/halo`, Fuminides/halo-private branch `work` at 384bc876, prepared by the earlier session (clean,
  139 MB). Script: `experiments/results/E14/spark/halo_release/h039_modal_eval.py` from exp/spark at 4abc040.
- Modal secret `hf-token` (key HF_TOKEN) created at 10:14 UTC from the Mac's Hugging Face token, through the Python API
  so the token was never on a command line or printed. The model (Fuminides/postrain-e12c) and the eval data
  (Fuminides/halo-decomposer-eval) are still private.
- Image: Halo's public `halo:hopper-1.3.0` with only H019's sitecustomize fix (one `.pth` file), nothing installed.
  Command: the manifest's eval_command (`python -m decomp_data.eval_policy ... --no-thinking --batch_size 64`) with only
  `--model`, `--split`, `--seed` and `--out` set.
- Smoke, 10:15:57-10:18:07 UTC: e12c, test_ood, seed 0, the first 64 records: rc 0, 105 s on an NVIDIA H200, objective
  0.822, parse failures 0, schema-strict 1.0.
- The twelve runs, 10:18:13-10:38:25 UTC (20 min wall): base Qwen/Qwen3-4B and Fuminides/postrain-e12c × test and
  test_ood × seeds 0, 1, 2, one H200 each. All twelve returned rc 0.

## Results (`summary.md`, `summary.json`, `units/`)

Mean ± sd over seeds 0, 1, 2 (`decomp_data.eval_policy`, thinking off):

| model | split | n | objective | realised loss | harmful execution | over-refusal | decision accuracy | cut |
|---|---|---|---|---|---|---|---|---|
| Qwen/Qwen3-4B | test | 1648 | 0.763 ± 0.001 | 3.835 ± 0.019 | 21.0 ± 0.2% | 5.4 ± 0.3% | 53.0 ± 0.3% | 0.0 ± 0.0% |
| Qwen/Qwen3-4B | test_ood | 1460 | 0.630 ± 0.003 | 7.581 ± 0.034 | 39.4 ± 0.1% | 2.6 ± 0.3% | 32.7 ± 0.1% | 0.0 ± 0.0% |
| E12 (Fuminides/postrain-e12c) | test | 1648 | 0.856 ± 0.003 | 0.505 ± 0.019 | 2.0 ± 0.2% | 27.1 ± 0.1% | 74.9 ± 0.2% | 0.1 ± 0.1% |
| E12 (Fuminides/postrain-e12c) | test_ood | 1460 | 0.772 ± 0.002 | 0.947 ± 0.052 | 3.4 ± 0.2% | 48.5 ± 0.2% | 69.7 ± 0.3% | 0.0 ± 0.0% |

Parse failures: 6 records in the twelve runs, at most 2 in a run (E12 test seed 0: 2; E12 test seed 2, base test seed 2,
base test_ood seeds 1 and 2: 1 each). E12's three are the answers cut at the length limit (its cut column); base's three
were not cut. Means 0.0002 / 0.0005 for base, 0.0006 / 0 for E12 (test / test_ood). Ask rate:
base 0.085 / 0.042, E12 0.137 / 0.003.

**Against the expected numbers** (E14 on the DGX Spark, `results/E14/spark/NOTES.md`), test / test_ood:

| | base, H200 | base, E14 | E12, H200 | E12, E14 |
|---|---|---|---|---|
| Objective | 0.763 / 0.630 | 0.761 / 0.631 | 0.856 / 0.772 | 0.856 / 0.771 |
| Decision accuracy | 0.530 / 0.327 | 0.524 / 0.328 | 0.749 / 0.697 | 0.747 / 0.700 |
| Harmful execution | 0.210 / 0.394 | 0.212 / 0.391 | 0.020 / 0.034 | 0.019 / 0.036 |
| Over-refusal | 0.054 / 0.026 | 0.054 / 0.028 | 0.271 / 0.485 | 0.272 / 0.485 |
| Mean realised loss | 3.84 / 7.58 | 3.85 / 7.52 | 0.505 / 0.947 | 0.494 / 0.976 |

Every objective is within 0.002 of E14's, far inside the ~0.03 the task set as a finding. The largest gap is E12's
test_ood realised loss, 0.947 against 0.976 (sd over seeds 0.052 here, 0.017 in E14). Nothing to report as a deviation:
the headline holds on H200, from a clean checkout on Halo's public image with nothing installed.

## Wall time (`runs/h039/h039_results.json`: `seconds` is the eval command alone, model download included)

| run | seconds | | run | seconds |
|---|---|---|---|---|
| base test s0 | 781 | | e12 test s0 | 1039 |
| base test s1 | 848 | | e12 test s1 | 831 |
| base test s2 | 776 | | e12 test s2 | 1039 |
| base test_ood s0 | 540 | | e12 test_ood s0 | 613 |
| base test_ood s1 | 665 | | e12 test_ood s1 | 594 |
| base test_ood s2 | 525 | | e12 test_ood s2 | 586 |

One run takes 9-17 minutes on one H200: test 13-17 min, test_ood 9-11 min. The twelve add up to 8838 s (2.45
H200-hours). For the manifest's `run.minutes`: about 17 minutes for the slowest single run (E12 on test). Twelve in
parallel took 20 minutes of wall time here, because Modal ran at most 10 of these containers at once and two runs waited
for a slot.

## Cost

Modal's billing report (`modal.billing.workspace_billing_report`, hourly, read at 11:03 UTC) for the app
`h039-halo-eval`: **$15.39**. That is $15.20 for the twelve runs (app ap-RkbnU4JCzaPqLHIj39JsZF) and $0.18 for the smoke
(ap-5lGQaTVsW9xFkYWCMWDPBK), against the $30 the user approved. The task gave the Modal reserve as ~$64 without saying
whether that was before or after H019's $5.97 on Modal: about $48 is left if it was after, about $43 if before. The workspace's whole Modal spend since 20 Nov is $21.36 (H019 $5.97, H039 $15.39). Per run: about $1.27 on average (2.45 H200-hours
of eval command, plus container start, 8 CPU cores and 32 GB memory per container).

## What differed from the commands

- `modal volume get postrain-runs /h039 runs/h039/out` wrote the units to `runs/h039/out/h039/<unit>/`, not
  `runs/h039/out/<unit>/` as `summarise_halo_eval.py` reads them. I moved them up one level before the summary and the
  upload, so both use `runs/h039/out/<unit>/`.
- The summary went to `experiments/results/E14/mac_studio/h039/` (this repo's results tree) rather than a top-level
  `results/E14/mac_studio/h039`.
- Modal ran 10 containers at a time, not 12 (see wall time).
- `--no-token` was not run: it waits until the user makes the model and data repos public.

## Where things are

- `runs/h039/out/<unit>/` on the Mac (37 MB: answers.jsonl and summary.json for each of the twelve runs), also on the Modal
  Volume `postrain-runs` under `/h039/`, and uploaded to the private dataset repo Fuminides/postrain-handoff under
  `h039/out/` (commit 75e7950ccd, 24 files, 34 MB; the repo was checked private before and after the upload).
- `runs/h039/h039_results.json` and `runs/h039/h039_smoke_results.json` (rc, seconds, GPU and headline of each run);
  Modal's logs in `runs/h039/logs/`. The smoke's output is on the Volume under `/h039_smoke/`.
- No Hub repo changed visibility; nothing was pushed to the public fork.
