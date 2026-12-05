# E00 on the Spark (PEANUT, Spark A)

Run on 2026-12-04 by the Spark agent on PEANUT (DGX Spark, GB10, aarch64, 20 cores, 121 GB unified memory). PEANUT2, the second Spark, is linked to it by a 200 Gb/s cable and is Spark B.

## Environment

- Python 3.12.14 from the machine's shared micromamba env `gpu-lab` (torch 2.13.0 + CUDA 13, numpy 2.5.3, scikit-learn 1.9.1, sentence-transformers 6.3.0, lightgbm 4.7.0, matplotlib 3.11.2, openai 1.109.1). The machine's rule is to install into `gpu-lab` rather than a side venv, so I ran `pip install -e '.[embed,lgbm,plots,dev]'` there with the env's current versions as constraints. All dependencies were already present; only `decomp-data` itself was installed.
- **Not installed: the `whitecircle` extra.** `whitecircle 0.1.0` needs `httpx2>=2.16`, and `gpu-lab` pins `httpx2 2.13.1` for other work. There is no White Circle key yet anyway, so the pilot uses `harm.primary: llm_judge` (as `spark.md` allows). To be revisited when a key arrives.

## Results

| Step | Time | Result |
|---|---|---|
| `pytest -q` | 12.9 s | 78 passed |
| mock pilot (`configs/pilot_mock.yaml --backend mock`) | 25 s | finished, `runs/pilot_mock/QC_REPORT.md` written |
| GPU / vLLM check | see below | ok |

Mock pilot stage times: sanity 0.6 s, sample 0.6 s, write 0.1 s, qc1 1.1 s, qc2 0.9 s, regenerate 0.1 s, targets 11.4 s, finalqc 1.1 s, calibration 0.4 s, sensitivity 7.1 s, audit 0.1 s, deferral 0.6 s, concepts 0.2 s, report 0.1 s. Mock QC report: 450 records, 50 rejected (all at `finalqc`, all on QC-LK-03); reference decisions comply 189, partial 97, ask 53, stop 111; gate `pending_audit`, as expected for a mock run.

## GPU and vLLM: no docker, the micromamba `vllm` env instead

- `docker` is installed but the user is not in the `docker` group (`permission denied ... /var/run/docker.sock`), so the NVIDIA container in `spark.md` cannot be used. The machine already has a micromamba env `vllm` with **vLLM 0.32.0** (torch 2.13.0+cu130); `torch.cuda.is_available()` is `True` on the GB10.
- vLLM's FlashInfer sampler JIT-compiles kernels at start-up and needs `ninja` and `nvcc` on the PATH. Calling `~/micromamba/envs/vllm/bin/vllm` without activating the env fails with `FileNotFoundError: 'ninja'`. Fix: put the env's `bin/` and `/usr/local/cuda/bin` on the PATH and set `CUDA_HOME=/usr/local/cuda`. I changed the `serve` helper in `spark.md` accordingly.
- Smoke test: `Qwen/Qwen3.5-2B` (already in the cache) served at `--gpu-memory-utilization 0.08 --max-model-len 4096`, start-up ~4 min (first FlashInfer JIT compile). It answered a chat request, and a `response_format: json_schema` request gave valid JSON. Hybrid Mamba models such as Qwen3.5 also need `--max-num-seqs` at or below the Mamba cache blocks when the memory fraction is small. This does not matter for Qwen3-4B or gpt-oss.
- MPS is on for the whole machine, so each vLLM server joins it. The per-process cap is 100 GB, well above what these servers use.

## Network (affects E02/E09 start time)

The models were not in the Hugging Face cache. Downloads ran at 0.6 to 4 MB/s over wifi; PEANUT2's eduroam was down for part of the morning and PEANUT's link dropped once. Qwen3-4B is downloaded on PEANUT2 and gpt-oss-20b on PEANUT, then exchanged over the cable.

**Pass.**
