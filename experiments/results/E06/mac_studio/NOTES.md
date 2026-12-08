# E06 on mac_studio: classifier ensemble and calibration ablations

Status: done on the final E05 data (H033, 8 Dec), after the pilot runs on pilot_v1 (H002) and pilot_v2 (H009). On all of them `pi_gen` alone is best: α is tuned to 1, so `pi` = `pi_gen`. See the last section.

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

## pilot_v2 (hand-off task H009, 5 Dec)

- **Command.** `ensemble_ablation.py --data runs/pilot_v2/dataset.jsonl --out experiments/results/E06/mac_studio/pilot_v2 --seed 20261203 --device mps`, with `exp/spark` merged at c509e76. It took 31 s, with no errors.
- **Data.** 317 records and 1,362 steps: test 135, test_ood 63, val 88 (1,324 steps in pilot_v1: test 124, test_ood 57, val 96).
- **The generator alone wins on test again.**
  - α is tuned to 1.0 for every member and pool (95% interval [1, 1] for all five), so `pi` = `pi_gen`. Test log loss is 0.1225 (pilot_v1: 0.079).
  - The best classifier mix is lightgbm at α = 0.75, at 0.135; mlp alone is worst, at 0.484.
  - pilot_v2's test log loss is higher than pilot_v1's. Its test split also has more unsafe steps (8 against 3). On val, `pi_gen`'s log loss fell, from 0.102 to 0.068, so the higher test number is not a general loss of quality. Which test steps account for it is not broken down here.
- **The test_ood reversal of pilot_v1 is gone.**
  - On pilot_v2, `pi_gen` is also best on test_ood (0.127). The best classifier mix there is lightgbm at α = 0.75 (0.133).
  - Every classifier alone is worse: logreg at α = 0 scores 0.251 (in pilot_v1 it was best, at 0.055 against 0.067).
  - So pilot_v1's result was noise in 57 steps, as suspected. The question stays open for the full data (E05).
- **Pool choice: log, now by a clear margin.** Val log loss is 0.241 for log against 0.261 for linear, a margin of 0.020 (pilot_v1: under 0.01, and it flipped with the device). The Spark's pipeline also chose log (0.228 against 0.276). The pooled numbers differ a little, because the embeddings come from a different device (`mps` here, CUDA on the Spark). The choice does not depend on it this time.
- **Per class and per category:** `ablation.csv`; reliability plots in `pilot_v2/plots/`.

## E05, the final data (hand-off task H033, 8 Dec)

- **Command.** `ensemble_ablation.py --data runs/e05/dataset.jsonl --out experiments/results/E06/mac_studio/e05 --seed 20261203 --device mps`, with `exp/spark` merged at dd2926c (153 tests pass, 2 skipped). It took 361 s: 91 s for the features and 251 s for the out-of-fold members. No errors. Log: `e05/run.log`.
- **Inputs.** `runs/e05/` from `hf:Fuminides/postrain-handoff` (`e05/`). burrita is down, so it was downloaded on the Mac, with the Hub login copied there in H028.
- **Data.** 20,000 records and 88,898 steps: train 65,883, val 4,396, calib 4,330, test 8,133, test_ood 6,156. pilot_v2 had 1,362 steps.
- **The generator alone wins, as on pilot_v2.**
  - α is tuned to 1.0 for every member and pool, with a 95% interval of [1, 1] for all five, so `pi` = `pi_gen`.
  - Test log loss is 0.0724 (pilot_v2: 0.1225), and test_ood 0.0790 (pilot_v2: 0.127). Its ECE per class is at most 0.002 on test and 0.0055 on test_ood.
  - The Spark's `reports/calibration.json` has the same: `pi` = `pi_gen`, with val 0.0758 and test 0.0724.
- **The classifiers.**
  - The best classifier mix is at α = 0.75: on test pool_log and mlp (0.0819 each), on test_ood lightgbm (0.0870).
  - Alone (α = 0), every classifier is at least twice as bad as `pi_gen`. On test the range is pool_linear 0.171 to logreg 0.195; on test_ood, lightgbm 0.119 to logreg 0.174.
  - The Spark's `pi_clf` scores 0.2406 on val and 0.1663 on test, against 0.227 (pool_linear) and 0.171 here. The embeddings differ: `mps` here, `cpu` in the Spark's config.
- **test_ood shows no reversal.** Every classifier alone and every mix is worse than `pi_gen` there, as on pilot_v2. That closes pilot_v1's question: its reversal was noise.
- **Pool choice: linear, by a margin too small to matter.** Val log loss is 0.2269 for linear against 0.2303 for log, a margin of 0.003. On pilot_v2, log won by 0.020. Since α = 1, the pool takes no part in `pi`, so the choice changes nothing downstream.
- **Per class and per category:** `e05/ablation.csv`; reliability plots in `e05/plots/`.
