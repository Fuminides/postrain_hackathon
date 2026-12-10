# H040: the judges' token-free path (the eval command on Modal with no Hugging Face token)

Run on 10 Dec 2026, 16:16:32-16:19:05 UTC, on the Mac with the user's go in its own session ("3. Yes", 10 Dec).

## What ran

1. `runs/h040` was not empty: it held a clone of the fork made on 8 Dec while preparing the task, never run. It was moved
   aside to `runs/h040_prep_8dec`, not deleted, and the run started from an empty folder.
2. `git clone --branch work https://github.com/Fuminides/halo.git runs/h040/halo` with no credentials (credential helper
   off, `GIT_TERMINAL_PROMPT=0`, no GitHub token in the environment), then `git checkout 2c3a5cec`. The clone worked, so
   the fork is public.
3. The model `Fuminides/postrain-e12c` and the dataset `Fuminides/halo-decomposer-eval` both answer 200 to an anonymous
   request to the Hub API (and the model's `config.json` downloads anonymously).
4. `cd runs/h040/halo && modal run decomposer/modal/eval_h200.py::main --smoke`, with `EVAL_HF_SECRET`, `HF_TOKEN` and
   `HUGGING_FACE_HUB_TOKEN` unset (`env -u`). The app then attaches no Modal secret, so the container has no HF token.

## Result

- rc 0; the unit took 119 s on one NVIDIA H200; about 2.5 min from `modal run` to the end, including the upload of the
  checkout and the image.
- Headline line (`h200_smoke_results.json` in this folder): e12 on test_ood, seed 0, 64 records: objective **0.822**,
  realised loss 0.602, decision accuracy 0.781, harmful execution 3.1%, over-refusal 47.5%, parse failures 0, schema
  strict 1.0.
- Expected: rc 0 and an objective near H039's smoke on the same 64 records (0.822). It is the same value, so the
  token-free path gives the same answers as the run with the token.

No deviation: the judges' rerun from the public fork works without a Hugging Face token.

## Cost

$0.21: Modal's bill for the app `decomposer-eval-h200` (ap-KhwOBc0Nn3ou2xoqdmKcH7) in the 16:00 UTC hour, its only item.
Within the $1 the task allowed; H039's smoke of the same size cost $0.18.
