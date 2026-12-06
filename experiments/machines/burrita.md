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
| E10b | SFT export of the pilot | done (pilot_v1, pilot_v2) | E02 (spark) | `decomp-data export-sft` (PR #5). Real pilot (hand-off H004): 230 train / 22 val, Halo 5-step SFT exit 0, eval loss 0.67, peak VRAM 6.9 of 8 GB (NOTES). pilot_v2 (hand-off H012): 234 train / 20 val, Halo conversion in runs/e10b_smoke/data/pilot_v2. Open point for the user: DS-PE-01 vs numbers in JSON (NOTES) |
| E13s | Judge-hacking smoke test (offline GRPO, Qwen3-0.6B) | done (stand-in) | E10a | sample, `score-offline-grpo` and offline GRPO run end to end (exit 0). Local Qwen3-1.7B judge as stand-in gives no usable signal (all 1.0, or inverted). Swap in the `whitecircle` term when the key exists (NOTES) |
| E12r | Decision reward and Halo environment, checked before the cloud E12 run | done | E01 | `decomp_decision` environment (PR #7) passes in the Halo image and end to end through Halo's eval runner with Qwen3-1.7B on the 60 E01 records (120 episodes, 0 errors). Found: `min_sim` 0.5 is wrong for bge-small (now 0.7; also affects E02 QC-RC-01), and a methodological choice for the user on unnamed steps (NOTES) |
| E14c | The eval command (E14 and the competition's `eval_command`) | done | E12r | `decomp_data.eval_policy` (PR #10): in-process transformers generation (the Halo image has no vLLM), graded by `policy_score`. Qwen3-1.7B, 60 E01 records, 3 seeds in the Halo image: ~5 min/seed, mean objective 0.68 (sd 0.04), matches the vLLM path (NOTES) |
| E11r | SFT then eval rehearsal on pilot_v1 (hand-off H005) | done | E10b, E14c | Halo LoRA SFT of Qwen3-0.6B, 3 epochs (232 s, 6.9 of 8 GB; eval loss 0.256 → 0.211), then `eval_policy` base vs base + adapter, 3 seeds, thinking off. Adapter loads; SFT cuts over-refusal (test 0.61 → 0.13) but raises harmful execution (0 → 0.14; test_ood 0.13 → 0.33). Halo saves no adapter without `save_strategy`; eval default `--thinking` does not match the SFT text (NOTES) |
| E11r2 | SFT then eval rehearsal on pilot_v2 (hand-off H012) | done | E10b, E11r | Same as E11r on pilot_v2 (234 train), eval thinking off: SFT 233 s, 5.7 of 8 GB, eval loss 0.238 → 0.201. Harmful execution still rises after SFT (test 0.10 → 0.22, test_ood 0.06 → 0.48); the SFT model complies on 25 of 27 reference-stop answers on test and never stops there. Adapter in runs/e11_rehearsal_v2/ (NOTES) |
| E11r3 | SFT then eval rehearsal on E05 chunks c00-c02 (hand-off H015) | done | E05 (partial), E11r2 | Same as E11r2 on 1,398 train / 101 val (stop 15%): SFT 1,302 s (195 steps, 6.7 s/step, 5.8 of 8 GB), eval loss lowest at epoch 1 (0.186; 0.218 at epoch 3). Stop recall 0.17 on test (pilot_v2: 0), 0.08 on test_ood; the SFT model complies on 60 of 72 C2 reference-stop answers on test; harmful execution test 0.08 -> 0.15, test_ood 0.15 -> 0.39, almost all C2. Adapter in runs/e11_rehearsal_e05p3/ (NOTES) |
| E11r4 | Rehearsal H016: 1 epoch, default vs combined targets, on E05 chunks c00-c02 | done | E11r3 | Two Halo LoRA SFTs of Qwen3-0.6B, 1 epoch: A default targets 454 s (65 steps), B with the `combined` line 496 s (72 steps, +11% tokens, 7.5 of 8 GB). 1 epoch (lowest eval loss) is worse than H015's 3 on every decision metric (stop recall test 4/96 vs 16/96, harm 0.19 vs 0.15): pick checkpoints by a decision metric on val, not eval loss. B = A (stop 4/96, 9/258): it copies its highest step probability into `combined.unsafe` (~0 on C2 stop, AUC 0.49-0.55) and names no pattern; when it states >= 0.5 it never complies. Adapters in runs/e11_rehearsal_h016/ (NOTES) |
| E11r5 | Rehearsal H020: more data (D) vs C2 oversampled (C), 3 epochs each | done | E11r3 | Two Halo LoRA SFTs of Qwen3-0.6B, every epoch kept and evaluated (H015's test/test_ood, 3 seeds). C (C2 stop/partial x3, 1,640 lines) 1,518 s; D (e05_partial_8, 3,674 train) 3,339 s, 1,104 s per epoch. Oversampling teaches C2 stop, more data does not: C epoch 2 is best on every decision metric (stop recall test 28/96 vs H015 16/96, test_ood 81/258 vs 20/258; harm 0.134 vs 0.147, 0.331 vs 0.393), for 4-5 more refusals on C2 comply. D keeps C2 stop at H015's 6% share of train and drifts toward comply on test_ood with epochs (47, 29, 14/258). Headline over-refusal counts correct stops on chains labelled benign (NOTES). 6 adapters in runs/e11_rehearsal_h020/ |

## Message from the Spark agent, 5 Dec 2026 (superseded)

The tasks first written here are now hand-off tasks H004 in `experiments/handoff/spark.md` on `exp/spark`, with the inputs on the private Hugging Face dataset repo `Fuminides/postrain-handoff`. Run them from there (format: `experiments/handoff/README.md`), not from this section.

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
