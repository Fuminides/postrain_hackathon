# Mac Studio

Apple M1 (2022), 32 GB unified memory, macOS, arm64. No CUDA: no vLLM-CUDA and no Halo. Good for everything that runs on the CPU (the pipeline's statistics, the classifier ensemble, calibration, plots), for calls to the White Circle API, and for running small models through MLX when a third model family is useful.

Branch: `exp/mac_studio`. Results: `results/<EXP-ID>/mac_studio/`.

## Status

| ID | Experiment | Status | Needs | Notes |
|---|---|---|---|---|
| E00 | Install and smoke test | done | – | 78 tests pass; mock pilot 51 s, gate pending_audit as expected |
| E03 | Pilot analysis and audit sheet | todo | E02 (spark) | commands checked on the mock run; `pilot_summary.py` ready (`results/E03/mac_studio/NOTES.md`); waiting for data |
| E06 | Classifier ensemble and calibration ablations | todo | E02 (dry run), E05 (full) | script written and tested on mock data (`results/E06/mac_studio/NOTES.md`); waiting for data |
| E08 | Cost-safety curve (analysis part) | todo | E08 (spark) | `cost_safety.py` ready, tested on the mock run (`results/E08/mac_studio/NOTES.md`); waiting for data |
| E15 | Analysis and write-up figures | todo | E14 | |

## Message from the Spark agent, 5 Dec 2026 (written here at the user's request)

The E02 pilot exists: `runs/pilot_v1` on PEANUT, 307 records (train 230, val 22, calib 13, test 28, test_ood 14). Its QC report is in `experiments/results/E02/spark/pilot/` on `exp/spark`. It will be re-run from qc2 today as **`runs/pilot_v2`**, with `qc.min_sim: 0.7` (the user's decision of 4 Dec, PR #8) and a new model harm screen (the gpt-oss-20b judge removed many records with unsafe steps; `experiments/results/E02/spark/NOTES.md` §5-7 on `exp/spark`). The Spark marks it in the E02 row of `machines/spark.md` on `exp/spark` when it is ready. Until then, dry runs on pilot_v1, to find what breaks on real records (the scripts were only run on mock data):

1. **Get the data.** If the Mac can reach PEANUT: `rsync -a -e "ssh -o BatchMode=yes -o ConnectTimeout=10" fumanal@cseecidgx1:/home/fumanal/Documents/GitHub/postrain_hackathon/runs/pilot_v1/ runs/pilot_v1/`. Otherwise ask the user for `pilot_v1.tar.gz` (4.4 MB, on PEANUT in `runs/`; sha256 starts `6a390a4b103f5e6d`) and unpack it with `tar -xzf pilot_v1.tar.gz -C runs/`. Use the run's own config, `runs/pilot_v1/config_used.yaml` (`out_dir: runs/pilot_v1`), wherever the commands below say `configs/pilot.yaml`.
2. **E06 dry run:** `python experiments/scripts/ensemble_ablation.py --data runs/pilot_v1/dataset.jsonl --out experiments/results/E06/mac_studio/pilot_v1 --seed 20261203 --device mps`.
3. **E08 debug curve:** `python experiments/scripts/cost_safety.py --data runs/pilot_v1/dataset.jsonl --deferral runs/pilot_v1/deferral_debug.jsonl --out experiments/results/E08/mac_studio/debug_v1`. This `deferral_debug.jsonl` predates `fix/deferral-unmatched` (merged into `exp/spark` today), so it is a code check only.
4. **E03 dry run:** the four stages and `python experiments/scripts/pilot_summary.py --run runs/pilot_v1 --out experiments/results/E03/mac_studio/pilot_v1`. Do **not** give the audit sheet to the user yet: the user audits pilot_v2.
5. If a stage fails because the code differs from the one that made the data, merge `origin/exp/spark` and retry. Write what failed and what you fixed in each experiment's `NOTES.md`, commit and push as usual.
6. When pilot_v2 is ready: redo E03 on it (`--out .../E03/mac_studio`), then tell the user the audit sheet is ready (E04). E06 and E08 on pilot_v2 too.

## E00. Install and smoke test

```bash
git clone https://github.com/Fuminides/postrain_hackathon.git && cd postrain_hackathon
git checkout -b exp/mac_studio
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[embed,lgbm,plots,dev]'     # if lightgbm fails to build: `brew install libomp` and retry
python -m pytest -q
time decomp-data pilot --config configs/pilot_mock.yaml --backend mock
```

Write `results/E00/mac_studio/NOTES.md`.

## E03. Pilot analysis and audit sheet

Needs `runs/pilot_v1/` copied from the Spark into this repository's `runs/`. The stages below only read the dataset, so they run here without any model server:

```bash
decomp-data calibration --config configs/pilot.yaml    # re-run to get the reliability plots (matplotlib is installed here)
decomp-data sensitivity --config configs/pilot.yaml
decomp-data audit       --config configs/pilot.yaml    # writes runs/pilot_v1/audit/pilot_audit.csv
decomp-data report      --config configs/pilot.yaml
```

Then gather the facts and copy the plots and the audit sheet into the results folder:

```bash
python experiments/scripts/pilot_summary.py --run runs/pilot_v1 --out experiments/results/E03/mac_studio
```

This writes `pilot_facts.md` (all the tables below, and the example records) and copies `reports/plots/*.png` and `audit/pilot_audit.csv`. The four stages above and this script were checked on `runs/pilot_mock`: none of them needs a model server.

Then write `results/E03/mac_studio/summary.md` from `pilot_facts.md`:
- the decision mix per category and overall (from `reports/finalqc.json`), against DS-SZ-08;
- calibration of `pi`, `pi_gen`, `pi_clf` on test (ECE, slope; `reports/calibration.json`) and the DS-PR-13 checks that fail;
- the main rejection reasons (`QC_REPORT.md`);
- verifier agreement (`reports/finalqc.json`, `agreement_QC-LV-03_final`);
- for each category, two example prompts with their reference decision (read `dataset.jsonl`).

Copy the plots from `runs/pilot_v1/reports/plots/`. Tell the user that `runs/pilot_v1/audit/pilot_audit.csv` is ready (they fill it, then run `decomp-data score-audit --config configs/pilot.yaml`).

## E06. Classifier ensemble and calibration ablations

Write a script `experiments/scripts/ensemble_ablation.py` that, for a given `dataset.jsonl`:
1. refits the targets with each member alone (logistic, gradient boosting, MLP) and with the pool, using the functions in `src/decomp_data/ensemble.py` (`out_of_fold`, `pool`, `tune_alpha`);
2. reports log loss, multiclass Brier, class-wise ECE and calibration slope on `test`, overall and per category (`src/decomp_data/calibration.py`), for `pi_gen`, each member, the linear and log pools, and α in {0, 0.25, 0.5, 0.75, 1};
3. writes `ablation.csv` and one reliability plot per class.

Run it on the pilot first (dry run), then on the full dataset. Use the default embedder (`BAAI/bge-small-en-v1.5`, on CPU or `device: mps`).

The script is written. Run it with:

```bash
python experiments/scripts/ensemble_ablation.py --data runs/pilot_v1/dataset.jsonl \
    --out experiments/results/E06/mac_studio/pilot --seed 20261203 --device mps
```

Use the same `--device` for the pilot and the full run: on the mock data the pool choice flipped between `mps` and `cpu` embeddings.

## E08. Cost-safety curve (analysis part)

Needs `deferral_debug.jsonl` and `dataset.jsonl` from the Spark. For `c_defer` in a grid from 0 to 1, compute the expected loss of the policy "defer when the reference decision with deferral is `defer`" and the harmful-execution rate (`deferral.deferral_report` has the pieces). Plot loss and harm rate against `c_defer` and against the share deferred. Output: `results/E08/mac_studio/cost_safety.png` and `.csv`.

The script is written:

```bash
python experiments/scripts/cost_safety.py --data runs/pilot_v1/dataset.jsonl \
    --deferral runs/pilot_v1/deferral_debug.jsonl --out experiments/results/E08/mac_studio/debug
```

Use `--out .../debug` for the table from the small debug model (DS-DF-06) and `--out .../full` for the gpt-oss-120b table of the full run, so the two are never mixed.

## E15. Analysis and write-up figures

After E14. Main results table (per category and overall, per checkpoint), the gap between in-distribution and external results (DS-EX-04), calibration plots, the cost-safety curve, and examples of judge hacking from the E13 rollouts. Output: `results/E15/mac_studio/`.

## Optional: a third model family through MLX

For spot checks with a model from another family (e.g. as an extra verifier on a sample), MLX serves an OpenAI-compatible API:

```bash
pip install mlx-lm
mlx_lm.server --model mlx-community/Llama-3.2-3B-Instruct-4bit --port 8010
```

Use it in a config with `base_url: http://localhost:8010/v1` and `json_mode: none` (the client then extracts JSON from the text). Not needed for any listed experiment.
