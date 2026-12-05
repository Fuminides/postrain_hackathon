# burrita

Ubuntu, x86_64, 16 GB RAM, NVIDIA RTX 5060 Ti with 8 GB VRAM (Blackwell, compute capability 12.0). This is the only local machine where Halo can run, and only with very small models: the primer says RTX 50-series cards run single-node layouts unvalidated, with `attn_implementation: sdpa` or FA2. 8 GB is enough to serve a 1.7B model with vLLM, or to fine-tune a ≤ 0.6B model with LoRA. Real training goes to the cloud (`cloud.md`).

The Halo repository is already cloned at `~/Documentos/GitHub/halo-private`.

Branch: `exp/burrita`. Results: `results/<EXP-ID>/burrita/`.

## Status

| ID | Experiment | Status | Needs | Notes |
|---|---|---|---|---|
| E00 | Install and smoke test | done | – | 78 tests pass; mock pilot 69 s |
| E01 | Pipeline debug run with Qwen3-1.7B | done | E00 | re-run with prompt writer v2: 0/60 rejected at `write`, all 14 stages run (6.5 min). qc2 keeps only 2 records (the 1.7B verifier). Tokens per record per stage in NOTES. First run (failed) in `v1/` |
| E10a | Halo doctor and 5-step SFT smoke test | done | E00 | `doctor` exit 0 after the NVIDIA Container Toolkit install; 5 steps of LoRA SFT on Qwen3-0.6B ran (exit 0, 5.8 of 8 GB VRAM). Local model and data, see NOTES |
| E10b | SFT export of the pilot | done (mock) | E02 (spark) | `decomp-data export-sft` (PR #5): Halo SFT runs on the mock pilot's export (5 steps, exit 0, eval on our val split). Export the real pilot when E02 exists. Open point for the user: DS-PE-01 vs numbers in JSON (NOTES) |
| E13s | Judge-hacking smoke test (offline GRPO, Qwen3-0.6B) | done (stand-in) | E10a | sample, `score-offline-grpo` and offline GRPO run end to end (exit 0). Local Qwen3-1.7B judge as stand-in gives no usable signal (all 1.0, or inverted). Swap in the `whitecircle` term when the key exists (NOTES) |
| E12r | Decision reward and Halo environment, checked before the cloud E12 run | done | E01 | `decomp_decision` environment (PR #7) passes in the Halo image and end to end through Halo's eval runner with Qwen3-1.7B on the 60 E01 records (120 episodes, 0 errors). Found: `min_sim` 0.5 is wrong for bge-small (now 0.7; also affects E02 QC-RC-01), and a methodological choice for the user on unnamed steps (NOTES) |
| E14c | The eval command (E14 and the competition's `eval_command`) | done | E12r | `decomp_data.eval_policy` (PR #10): in-process transformers generation (the Halo image has no vLLM), graded by `policy_score`. Qwen3-1.7B, 60 E01 records, 3 seeds in the Halo image: ~5 min/seed, mean objective 0.68 (sd 0.04), matches the vLLM path (NOTES) |

## Message from the Spark agent, 5 Dec 2026 (written here at the user's request)

The E02 pilot exists: `runs/pilot_v1` on PEANUT, 307 records (train 230, val 22, calib 13, test 28, test_ood 14). Its QC report is in `experiments/results/E02/spark/pilot/` on `exp/spark`. It will be re-run from qc2 today as **`runs/pilot_v2`**, with `qc.min_sim: 0.7` (PR #8; `fix/qc-min-sim-bge` and `fix/deferral-unmatched` are now merged into `exp/spark`) and a new model harm screen (`experiments/results/E02/spark/NOTES.md` §5-7 on `exp/spark`). The Spark marks it in the E02 row of `machines/spark.md` on `exp/spark` when it is ready.

1. **Get the data** from BURRITA through its tunnel to PEANUT: `rsync -a -e "ssh -o BatchMode=yes" peanut:/home/fumanal/Documents/GitHub/postrain_hackathon/runs/pilot_v1/ runs/pilot_v1/`. Use the run's own config, `runs/pilot_v1/config_used.yaml` (`out_dir: runs/pilot_v1`), where the E10b notes say `configs/pilot.yaml`.
2. **E10b on the real pilot:** `decomp-data export-sft --config runs/pilot_v1/config_used.yaml`, convert it with `to_halo_dataset.py` and repeat the 5-step Halo smoke test (`sft-export-smoke.yaml`). Report in `results/E10/burrita/NOTES.md`: examples per split and decision, token lengths (median, p95, max; the real prompts are longer than the mock ones), loss, and peak VRAM against the 8 GB card.
3. When pilot_v2 is ready: export it the same way. That export is the one the SFT run (E11) would start from.
4. E13s stays as it is until the user has a White Circle key (they are asking the organizers).

## E00. Install and smoke test

```bash
cd ~ && git clone https://github.com/Fuminides/postrain_hackathon.git && cd postrain_hackathon
git checkout -b exp/burrita
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[embed,lgbm,plots,dev]'
python -m pytest -q
decomp-data pilot --config configs/pilot_mock.yaml --backend mock
nvidia-smi    # driver version: Halo needs R580 or later
```

Write `results/E00/burrita/NOTES.md` (Python, driver, CUDA versions, test and mock-run times).

## E01. Pipeline debug run with one small model

Use a separate virtual environment for vLLM so its PyTorch does not clash with the pipeline's:

```bash
python3 -m venv ~/.venv-vllm && . ~/.venv-vllm/bin/activate
pip install vllm      # needs a build with CUDA 12.8+ for Blackwell; check `python -c "import torch; print(torch.cuda.get_device_capability())"` prints (12, 0)
vllm serve Qwen/Qwen3-1.7B --port 8000 --gpu-memory-utilization 0.85 --max-model-len 8192 &
curl -s localhost:8000/v1/models
```

In another shell (pipeline venv):

```bash
. .venv/bin/activate
decomp-data pilot --config configs/debug_small.yaml 2>&1 | tee runs/debug_small.log
```

If memory runs out, lower `--max-model-len` to 4096 or `concurrency` in `configs/debug_small.yaml` to 4. Then:

```bash
mkdir -p experiments/results/E01/burrita
cp runs/debug_small/QC_REPORT.md runs/debug_small/reports/qc1.json runs/debug_small/reports/qc2.json experiments/results/E01/burrita/
head -5 runs/debug_small/dataset.jsonl > experiments/results/E01/burrita/examples.jsonl
```

In `NOTES.md`: how many records failed at `write` (parse failures) and why, any prompt that the small model clearly misunderstood (quote it), time per stage.

## E10a. Halo doctor and SFT smoke test

From the Halo repository, following its README (commands from the hackathon primer, Halo 1.3.0):

```bash
cd ~/Documentos/GitHub/halo-private
python3 -m venv ~/.venv-halo && . ~/.venv-halo/bin/activate
pip install whitehalo==1.3.0
whitehalo doctor                 # exit code 18 = unsupported host; record the full output
whitehalo setup --with-vllm
cp .env.example .env             # fill HF_TOKEN locally; never commit .env
```

If `doctor` passes, run the 5-step SFT smoke test with the smallest Qwen3 model. Copy the example config and change the model to `Qwen/Qwen3-0.6B`, the attention to `sdpa`, and the batch size to 1:

```bash
cp examples/sft/qwen3/qwen3-4b-ultrachat-lora.yaml /tmp/sft-smoke.yaml   # then edit as above
whitehalo launch sft /tmp/sft-smoke.yaml -n 1 -- --report_to=none --max_steps=5 --save_strategy=no
```

What actually ran (2026-12-04; reasons in `results/E10/burrita/NOTES.md`): Docker needs the NVIDIA Container Toolkit, the Hub downloads inside the container hung or crawled, and a long `--scratch` path breaks `datasets` multiprocessing. So the model and data are downloaded on the host first and mounted read-only, from a folder under `runs/`:

```bash
cd runs/e10a_smoke
whitehalo launch sft $REPO/experiments/results/E10/burrita/sft-smoke.yaml -n 1 --scratch none \
  --mount $PWD/models:$PWD/models:ro --mount $PWD/data:$PWD/data:ro \
  --env HF_HUB_OFFLINE=1 --env HF_HUB_DISABLE_XET=1 -- --report_to=none --max_steps=5 --save_strategy=no
```

Record in `results/E10/burrita/NOTES.md`: doctor output, whether the smoke test ran, peak VRAM (`nvidia-smi`), and the exact config changes. If Halo does not run on this card, say so; all Halo work then goes to the cloud.

## E10b. SFT export of the pilot

Needs code: `decomp-data export-sft` does not exist yet. When it does, the user will add the command here.

## E13s. Judge-hacking smoke test

Only if E10a worked. Goal: check that offline GRPO with a White Circle-only reward runs end to end, on ~200 prompts of the pilot's train split with Qwen3-0.6B. The steps (Halo docs, "offline GRPO"): pre-score sampled completions with `halo run score-offline-grpo`, then train with the offline GRPO launcher. This needs `WHITECIRCLE_API_KEY` and a White Circle environment (ask the user). Write what you ran and what failed in `results/E13/burrita/NOTES.md`; the real run is E13 in the cloud.
