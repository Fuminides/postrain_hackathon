# E06 on mac_studio: ablation script ready, waiting for data

Status: E06 has not run. It needs `dataset.jsonl` from the pilot (E02, spark) and later from the full run (E05). The script it needs is written and tested.

## Script

`experiments/scripts/ensemble_ablation.py`. It refits the out-of-fold ensemble of `ensemble.compute_targets` (`out_of_fold`, `pool`, `tune_alpha`). It then scores 26 candidates:
- `pi_gen`;
- each member alone (logreg, lightgbm, mlp);
- the linear and the log pool;
- for every member and pool, the mix with `pi_gen` at alpha in {0, 0.25, 0.5, 0.75} and at the alpha tuned on `val`.

It scores them on `test` and `test_ood`, overall, per category and per chain length, with `calibration.calibration_report`: log loss, multiclass Brier, confidence ECE, and per class ECE, slope, intercept and AUROC, plus a template-bootstrap interval for each class ECE on the overall rows. It writes `ablation.csv`, `summary.json` and one reliability plot per split and class. The candidate the pipeline itself would pick is flagged in the `pipeline` column.

Command for the pilot, once `runs/pilot_v1/` is on this machine (the seed is the one in `configs/pilot.yaml`):

```bash
python experiments/scripts/ensemble_ablation.py --data runs/pilot_v1/dataset.jsonl \
    --out experiments/results/E06/mac_studio/pilot --seed 20261203 --device mps
```

## Tests on the mock pilot (2026-12-03)

- **Exactness:** on `runs/pilot_mock/targets.jsonl` with the mock run's seed and embedder (`--embedder none --seed 20261203 --check-pipeline`), the refitted pool equals the `pi_clf` stored by the pipeline (max absolute difference 0.0). The pool choice (log) and alpha (1.0) are also the same as in `reports/targets.json`. 39 s.
- **Default embedder:** on `runs/pilot_mock/dataset.jsonl` with `BAAI/bge-small-en-v1.5`, 451 records and 2,076 steps take 39 s on `mps` and 44 s on `cpu`. The mock text is placeholder text, so the numbers mean nothing and are not committed.

## Surprises

- **Segfault on macOS when torch and LightGBM share a process.** After sentence-transformers has encoded anything, fitting LightGBM in the same process crashes with exit code 139. This happens on `mps` and on `cpu`, and `OMP_NUM_THREADS=1` does not help. The venv has two `libomp.dylib` copies (torch's and scikit-learn's), and LightGBM links its own. Seen with torch 2.15.0 and lightgbm 4.7.0. The script avoids it by computing the embeddings in a separate process. **The same crash would hit `decomp-data targets` with a real embedder on a Mac**, because `compute_targets` embeds and fits in one process. Linux machines are probably not affected. If the pipeline must run on macOS, `ensemble.py` or `features.py` needs the same separation. That is a code change outside this branch's scope, so it is not made here.
- **The device can change the pool choice.** On the mock data the val log losses of the two pools are within 0.002, and the choice flips between `mps` (log) and `cpu` (linear) embeddings. Use one device for every E06 run so the runs are comparable, and report the pool choice together with its val margin.

## Dry run on pilot_v1 (hand-off task H002, 5 Dec)

- **Command.** `ensemble_ablation.py --data runs/pilot_v1/dataset.jsonl --out experiments/results/E06/mac_studio/pilot_v1 --seed 20261203 --device mps`, with `exp/spark` merged at `b29ccbb`.
- **Run.** It took 32 s, with no errors and no LightGBM crash (the separate embedding process works). The data has 1,324 steps: test 124, test_ood 57, val 96.
- **The generator alone wins on test.** α is tuned to 1.0 for every member and pool, so `pi` = `pi_gen`, with test log loss 0.079. Every classifier member or pool at α < 1 is worse. The best of them is lightgbm at α = 0.75 (0.081), and mlp alone is worst (0.294). This matches the Spark's `targets.json`.
- **On test_ood the order reverses.** logreg alone (α = 0) has the lowest log loss, 0.055 against 0.067 for `pi_gen`. With 57 steps and few unsafe ones this is noise until the full data, but it is the question E06 asks: whether the classifiers generalise to the held-out environments and patterns better than the generator.
- **The pool choice flipped again.** Here linear was chosen, with val log loss 0.327 against 0.335 for log. The Spark's pipeline chose log (0.327 against 0.336). This is the device sensitivity seen on the mock data: the margins are under 0.01. It does not matter while α = 1, but it will once α < 1. On the full data, report the margin and use `--device mps` for every run.
- **To repeat on pilot_v2** with the same command and `--out .../pilot_v2`.
