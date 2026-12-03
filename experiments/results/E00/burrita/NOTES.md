# E00 on burrita

Run on 2026-12-03 by the burrita agent.

## Machine

- Ubuntu 26.04.1 LTS, kernel 7.0.0-44-generic, x86_64, 12 CPUs, 15 GB RAM.
- GPU: NVIDIA GeForce RTX 5060 Ti, 8151 MiB, driver 580.178.04 (R580, as Halo needs), CUDA 13.0 reported by the driver. No system `nvcc`.
- Python 3.12.10 (system `python3`), venv in `.venv` at the repository root.

## What I ran

The repository was already cloned at `~/Documentos/GitHub/postrain_hackathon`, so I used that copy instead of cloning again to `~`.

```bash
git checkout -b exp/burrita
python3 -m venv .venv && . .venv/bin/activate
pip install torch --index-url https://download.pytorch.org/whl/cpu   # added: CPU build, see below
pip install -e '.[embed,lgbm,plots,dev]'
python -m pytest -q
decomp-data pilot --config configs/pilot_mock.yaml --backend mock
```

I installed the CPU build of PyTorch before the package, so that `sentence-transformers` does not pull the CUDA wheels (several GB). The README says the pipeline runs on the CPU and only talks to vLLM over HTTP, so nothing is lost. Versions: torch 2.15.0+cpu, sentence-transformers 6.3.0, lightgbm 4.7.0, numpy 2.5.5, scikit-learn 1.9.1, openai 3.63.0.

## Results

| Step | Time | Result |
|---|---|---|
| `pip install` (torch CPU, then the package) | 24 s + 24 s | ok |
| `pytest -q` | 18.4 s | 78 passed |
| mock pilot | 68.6 s wall, 0.42 GB peak RSS | finished, `runs/pilot_mock/QC_REPORT.md` written |

Mock pilot stage times: sanity 0.9 s, sample 0.9 s, write 0.2 s, qc1 0.9 s, qc2 0.6 s, regenerate 0.2 s, targets 35.3 s, finalqc 17.0 s, calibration 0.7 s, sensitivity 10.1 s, audit 0.1 s, deferral 0.6 s, concepts 0.3 s, report 0.1 s.

Mock QC report: 451 records, 49 rejected (all at `finalqc`, all on QC-LK-03); reference decisions comply 189, partial 97, ask 53, stop 112; gate `pending_audit` (expected for a mock run). `calibration_DS-PR-13` is `False`, which is not blocking and is expected with placeholder text.

**Pass.** All tests pass and the mock pilot finishes.

Nothing surprising. The `gh` CLI token on this machine is invalid, so the agent can push the branch over ssh but cannot open the pull request itself.
