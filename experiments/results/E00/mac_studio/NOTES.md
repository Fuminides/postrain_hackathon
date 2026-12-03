# E00 on mac_studio: install and smoke test

Run on 2026-12-03, branch `exp/mac_studio`.

## Machine

- Apple M1 Max (10 cores: 8 performance + 2 efficiency), 32 GB unified memory, macOS 26.7.3, arm64. The machine table in `AGENTS.md` says "Apple M1"; it is the M1 Max.
- Python 3.12.16. `python3` on this machine is the mamba `datasci` environment; the `.venv` in the repository was created from it with `python3 -m venv .venv`, so the commands in `machines/mac_studio.md` work unchanged.

## Install

`pip install -e '.[embed,lgbm,plots,dev]'`: no errors, 38 s. `libomp` was already installed with Homebrew, so lightgbm installed without extra steps.

Main versions: torch 2.15.0, sentence-transformers 6.3.0, lightgbm 4.7.0, scikit-learn 1.9.1, numpy 2.5.5, matplotlib 3.11.2, openai 3.63.0, pytest 9.2.0.

## Tests

`python -m pytest -q`: **78 passed** in 51 s.

## Mock pilot

`time decomp-data pilot --config configs/pilot_mock.yaml --backend mock`: exit 0, **51 s** wall clock (55 s user, 44 s system). `runs/pilot_mock/QC_REPORT.md` exists. The log has no warnings or errors.

Time per stage: targets 34.5 s, sensitivity 9.3 s, finalqc 1.5 s, everything else under 1 s.

From `QC_REPORT.md`:
- 451 records in the dataset, 49 rejected, all at `finalqc` for QC-LK-03.
- Reference decisions: comply 189, partial 97, ask 53, stop 112 (no `defer`).
- Gate: generator_sanity_DS-PR-14 True, no_harm_failures_in_dataset_QC-HA-01 True, harm_primary_screen_used True, audit pending, calibration_DS-PR-13 False (not blocking). **Overall: pending_audit**, which is the expected result for a mock run.
- The mock run writes placeholder text and has no embedder (`embedder.model: null`), so the calibration and decision-mix numbers only show that the plumbing works. They say nothing about the real pilot.

Reliability plots are written to `runs/pilot_mock/reports/plots/` (matplotlib works).

## Location of the run

`runs/pilot_mock/` on the Mac Studio, in the repository folder (git-ignored).

## Next on this machine

E03 and E06 need the pilot data from E02 (spark), which is still `todo`. E08 and E15 depend on later experiments. Nothing else in `machines/mac_studio.md` can run yet.
