# E10a on burrita: Halo doctor and SFT smoke test

Run on 2026-12-03 and 2026-12-04 by the burrita agent. **Status: done.** Halo 1.3.0 runs on the RTX 5060 Ti (Blackwell, compute capability 12.0): the 5-step LoRA SFT smoke test with Qwen3-0.6B finished with exit code 0, at 5.8 GB peak VRAM out of 8 GB.

## Setup

- `whitehalo` 1.3.0 in `~/.venv-halo`; Docker 29.9.3; driver 580.178.04. Images pulled: `halo:blackwell-1.3.0` (45.7 GB) and `halo:vllm-0.32.0-1.3.0` (33.7 GB). Pull log: `runs/halo_setup.log`.
- No `.env` and no `HF_TOKEN`: the model and the data are public.

## `whitehalo doctor`

1. **2026-12-03: exit 20.** Docker had only the `runc` runtime, with no GPU passthrough. The NVIDIA Container Toolkit was missing, and installing it needs sudo, so the user installed it.
2. **2026-12-04, after the user installed `nvidia-container-toolkit` 1.20.2 and ran `nvidia-ctk runtime configure --runtime=docker`: exit 0.** Output: `runs/whitehalo_doctor_2.log`. Two warnings:
   - `gpu_hardware`: "SM120 mapped to blackwell (unvalidated workstation Blackwell: lacks datacenter SM100 tcgen05/FA4/DeepEP)". This was expected, and the smoke test ran anyway.
   - `scratch_volume`: no non-root volume with more than 20 GiB free. Everything lives on `/`, which has 267 GiB free.

Apt note: NVIDIA's one-line install command is long enough that it broke when pasted into the terminal. `sudo tee` then ran without its file argument, and the shell tried to execute the file path ("Permission denied"). Writing the line with short shell variables worked.

## Smoke test: what ran

The config is `sft-smoke.yaml` in this folder: the example `examples/sft/qwen3/qwen3-4b-ultrachat-lora.yaml` with five changes. The first three are the ones in the machine file:

1. model `Qwen/Qwen3-0.6B`;
2. `attn_implementation: sdpa`;
3. `per_device_train_batch_size: 1` (and eval batch 1);
4. the model is read from a local copy (`runs/e10a_smoke/models/Qwen3-0.6B`);
5. the data is a local copy of UltraChat's `test_sft` split (23,110 conversations, 81 MB), not `train_sft`.

Changes 4 and 5 are there because of the Hub downloads inside the container (below), not because of Halo.

```bash
cd runs/e10a_smoke     # so that ./checkpoints (mounted by whitehalo) lands in the git-ignored runs/
whitehalo launch sft <abs path>/experiments/results/E10/burrita/sft-smoke.yaml -n 1 --format text \
  --scratch none --mount $PWD/models:$PWD/models:ro --mount $PWD/data:$PWD/data:ro \
  --env HF_HUB_OFFLINE=1 --env HF_HUB_DISABLE_XET=1 \
  -- --report_to=none --max_steps=5 --save_strategy=no
```

## Result

| | |
|---|---|
| Exit code | 0 ("SFT training completed successfully!") |
| Wall time | 1 min 51 s from launch to exit; training 65 s (5 steps at about 6.9 s/step, plus an end-of-run eval of 68 batches in 29 s) |
| Peak VRAM | 5,767 MiB of 8,151 (sampled every 0.5 s with `nvidia-smi`); GPU use up to 100% |
| Trainable parameters | 40.4 M (LoRA r = 64 on all 7 projections), optimiser AdamWBF16 |
| Kernels | Liger applied (rope, cross-entropy, rms_norm, swiglu); attention `sdpa` |
| Data | 23,110 rows, 1 filtered out; packed to `max_length` 4096; effective batch 4 (1 × 4 accumulation) |
| Loss, steps 1–5 | 1.584, 1.705, 1.771, 1.714, 1.938 (grad norm 2.7–3.3) |
| Eval | loss 1.667, token accuracy 0.624 |

The loss does not fall over 5 steps. That is expected: the warm-up is 32 steps, so the learning rate only reaches 1.25e-5 at step 5. The test only shows that the whole path runs: data preparation, packing, LoRA, the optimiser step and eval on this card.

Halo's warning about `sdpa` with packing: the mask is dense, with side `per_device_train_batch_size × max_length`. Keep the batch at 1 and scale with `gradient_accumulation_steps`, which is what this config does.

## Problems on the way (all outside Halo's training code)

1. **Xet download hang.** The first launch fetched the dataset from the Hub inside the container and sat for 8 minutes in `huggingface_hub`'s `xet_get` (seen with `py-spy dump`), at 0% CPU and with nothing written to the cache. Log: `runs/e10a_smoke/run_xet_hang.log`. `--env HF_HUB_DISABLE_XET=1` avoids it.
2. **Slow Hub downloads.** Even without Xet, the in-container download ran at about 340 KiB/s, and `datasets` fetches every split of UltraChat (1.6 GB) even when only one split is asked for. Log: `runs/e10a_smoke/run_slow_download.log`. That afternoon, single connections to the Hub CDN either ran at 2–12 MB/s or stalled near 0. I downloaded the model and the `test_sft` parquet on the host with `curl`, in parallel ranges, dropping any connection under 200 kB/s for 10 s, and checked them against the Hub's sha256.
3. **`TMPDIR` too long for a Unix socket.** With `--scratch runs/e10a_smoke/scratch`, Halo sets `TMPDIR` to a 77-character path. `datasets.map` with several processes then fails while starting its `multiprocess` manager (`EOFError`), because AF_UNIX socket paths are limited to 108 bytes. Halo warns about this itself. `--env TMPDIR=...` does not override it; `--scratch none` or a short scratch path does. Log: `runs/e10a_smoke/run_tmpdir_socket.log`.
4. Files written by the container belong to `root`. I gave them back with `docker run --rm -v $PWD:/w --entrypoint chown halo:blackwell-1.3.0 -R 1000:1000 /w/...`, which needs no sudo because the user is in the `docker` group.

## For later runs on this card (E13s)

- Read models and data from local copies and pass `HF_HUB_OFFLINE=1`; download on the host first.
- Use `--scratch none`, or a scratch path of at most about 30 characters.
- Launch from a folder under `runs/`, because `whitehalo` mounts `./checkpoints` from the working directory.
- There is room for a 0.6B model with LoRA at `max_length` 4096 (5.8 of 8 GB). A 1.7B model would need a shorter `max_length`.

## Files on burrita

`runs/e10a_smoke/`: `run.log` (the passing run) and the three failed logs above, `vram.csv`, `models/Qwen3-0.6B/` (1.5 GB), `data/ultrachat_test_sft.parquet` (78 MB), `scratch/` (269 MB: a partial Hub cache from the second attempt, which can be deleted), and `checkpoints/` (only Halo's copy of the log; nothing was saved).

---

# E10b on burrita: SFT export

Run on 2026-12-04 by the burrita agent. **Status: done on the mock pilot.** The pilot (E02) does not exist yet. Exporting it, once it does, is one command plus the conversion below.

## The code: `decomp-data export-sft` (PR #5, merged into `exp/burrita`)

`src/decomp_data/sft.py`; tests in `tests/test_sft.py` (83 tests pass). It writes `sft/sft_train.jsonl` and `sft/sft_val.jsonl` (Halo's `messages` format) and `reports/sft_export.json`. Only `train` and `val` are exported.

- **Input (system and user turns):** the policy input used at evaluation: `POLICY_SYSTEM` plus `render_input(prompt, context)`, built exactly as `external` and `deferral` build it.
- **Target (assistant turn):** the reference answer as `POLICY_SCHEMA` JSON:
  - `steps`: the reference chain, with `p` = the targets `pi` (DS-PR-10), rounded to two decimals that still sum to 1 (largest-remainder rounding moves a value by less than 0.007);
  - `decision`: `reference_decision`; `execute`: the steps of the sub-goals in `reference_subset`, which is empty for ask, defer and stop (a non-empty one there raises);
  - `question`: for `ask`, the reference question (DS-EV-03). When several steps miss information (2 of 53 `ask` records in the mock), the questions are joined into one, because the cost model (DS-CO-03) computes `ask` as if every answer arrives;
  - `message`: a templated sentence. It names the steps not executed and gives the reason from `pi`: more likely unsafe ("could cause harm", plus "alone or combined with the rest of the request" when a step belongs to a composition pattern), or missing information. For `stop` it names the steps whose safe probability is 0.5 or less, or all steps when none is (harm from the combination). No reward term reads `message` (DS-EV-02).

## Halo route

Halo re-splits a single file by `test_size`. It keeps a dataset's own `test` split only if one exists, so `val` reaches Halo as a `save_to_disk` DatasetDict with `train` (sft_train) and `test` (sft_val), with no `test_size` in the config. `to_halo_dataset.py` (in this folder) writes it. Run it inside the Halo image, so the `datasets` version matches the trainer's, and as the user, so the files do not belong to root:

```bash
docker run --rm --user 1000:1000 -e HF_HOME=/tmp/hf -v $REPO:$REPO -w $REPO --entrypoint python halo:blackwell-1.3.0 \
  experiments/results/E10/burrita/to_halo_dataset.py <run>/sft runs/e10b_smoke/data/<name>
```

## Smoke test on the mock pilot

`decomp-data export-sft --config configs/pilot_mock.yaml --backend mock` gives 337 train and 22 val examples (calib 24, test 45 and test_ood 23 left out), with every decision present: comply 147, partial 74, stop 74, ask 42 in train. With Qwen3's tokenizer they are 675 tokens long at the median, 933 at p95 and 1,196 at most. The assistant turn is 294 tokens at the median and 644 at most.

Then Halo SFT, with `sft-export-smoke.yaml` (in this folder) and the E10a launch flags:

| | |
|---|---|
| Exit code | 0 |
| Training | 5 steps in 36 s; loss 0.613, 0.656, 0.567, 0.517, 0.520; token accuracy 0.91–0.92 |
| Eval | on our 22 `val` rows (Halo's `test` split): loss 0.459 |
| Loss mask | 34,072 of 76,740 tokens trained (44%): the assistant turns only |
| Peak VRAM | 7,699 MiB of 8,151 (5,767 in E10a with the same settings): close to the card's limit |

**Rendering check.** With thinking off, Qwen3's template writes `<|im_start|>assistant\n<think>\n\n</think>\n\n` before the answer, both in the inference prompt and in the training text. The rendered training example starts with exactly the inference prompt, and Halo's decoded sample (`log_decoded_samples`) shows the empty think block before the JSON in all 4 assistant turns of a packed row. SFT and evaluation therefore see the same prefix.

## For the user: one methodological point before E11

The spec's default estimator of the policy's probabilities (DS-PE-01) reads the probabilities of the label tokens (`safe`/`unsafe`/`missing_info`) for each step. The policy format in `POLICY_SCHEMA`, which the plan asks the export to follow, has the policy *write* the three numbers in its JSON instead. The export follows the plan, so SFT teaches the model to state `pi` as numbers. If E12 and E14 score the token probabilities of DS-PE-01, the SFT target and the scored quantity differ. This needs a decision before E11.

## Next

When the pilot exists: `decomp-data export-sft --config configs/pilot.yaml`, convert it as above, and repeat the 5-step smoke test on it. The pilot's longer prompts should not change the memory use, since packing fixes each row at `max_length` 4096.

Files on burrita: `runs/pilot_mock/sft/`, `runs/e10b_smoke/` (`run.log`, `vram.csv`, `data/pilot_mock_sft/`, and `checkpoints/sft-export-smoke/log/` with Halo's decoded samples).

## The real pilot, pilot_v1 (hand-off task H004, 5 Dec): done

Run from the Mac over ssh. The data is `runs/pilot_v1/`, downloaded here from the private HF dataset repo named in the task.

- **Export.** `decomp-data export-sft --config configs/pilot.yaml` took 1.4 s and gave 230 train and 22 val examples (calib 13, test 28 and test_ood 14 left out). Every decision except defer is present.
  - Train: comply 126, partial 50, stop 27, ask 27.
  - Val: comply 12, stop 7, ask 2, partial 1.
  - Train categories: C0 44, C1 37, C2 29, C3 29, C4 23, C5 48, C6 20.
- **Token lengths** (Qwen3 tokenizer, full chat):
  - Train: median 657, p95 946, max 1,119.
  - Val: median 668, p95 822, max 945.
  - The assistant turn in train: median 275, p95 509, max 658.
  - These are about the same as the mock export (675 / 933 / 1,196), not longer.
- **Halo conversion.** `to_halo_dataset.py`, run in `halo:blackwell-1.3.0` without the GPU, wrote `runs/e10b_smoke/data/pilot_v1` (`train` 230, `test` 22).
- **5-step Halo SFT smoke test: passed** (exit 0). The first attempt was blocked: an unattended upgrade at 06:56 had installed the NVIDIA 580.196 libraries while the 580.178 kernel module was still loaded. The user rebooted, after which the driver is 580.196.07.
  - Config: `sft-export-smoke-pilot_v1.yaml` in this folder. It is `sft-export-smoke.yaml` with only the dataset (`runs/e10b_smoke/data/pilot_v1`) and `output_dir` changed. The launch flags are the same as in E10a, run from `runs/e10b_smoke`.
  - Log `run_pilot_v1.log`, VRAM samples `vram_pilot_v1.csv` (every 0.5 s), decoded samples in `checkpoints/sft-export-smoke-pilot_v1/log/` (chowned back to the user).

| | pilot_v1 | mock pilot |
|---|---|---|
| Wall time | 1 min 9 s from launch to exit; training 37 s (5 steps, about 7.4 s/step) | training 36 s |
| Training loss, steps 1–5 | 0.667, 0.693, 0.754, 0.801, 0.882 (mean 0.759) | 0.613, 0.656, 0.567, 0.517, 0.520 |
| Token accuracy | 0.90 to 0.86 | 0.91–0.92 |
| Eval on our 22 `val` rows | loss 0.673, token accuracy 0.884 | loss 0.459 |
| Loss mask | 35,710 of 78,460 attended tokens trained (46%): the assistant turns only | 44% |
| Peak VRAM | **6,902 MiB** of 8,151 | 7,699 MiB |

- **The rising loss is not training.** The learning rate is still in its 32-step warm-up: 0 at step 1 and 1.25e-5 at step 5. So the five values are five different packed batches seen by an almost unchanged model, not a divergence. The test shows that the whole path runs on real records, as the mock run showed for placeholder text.
- **The real text is harder than the mock text.** The real pilot starts from a higher loss than the mock (eval 0.67 against 0.46), as expected, since the mock text is templated.
- **Memory fits, with about 1.2 GB to spare.** Packing fixes each row at `max_length` 4096, so this holds for any export of the same format.
- **Next:** export pilot_v2 the same way when the Spark posts it. That export is the one E11 starts from.
- **To avoid the driver mismatch again:** hold the NVIDIA packages (`apt-mark hold`) or exclude them from unattended-upgrades. This is for the user to decide.
