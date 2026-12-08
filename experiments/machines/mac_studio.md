# Mac Studio

Apple M1 (2022), 32 GB unified memory, macOS, arm64. No CUDA: no vLLM-CUDA and no Halo. Good for everything that runs on the CPU (the pipeline's statistics, the classifier ensemble, calibration, plots), for calls to the White Circle API, and for running small models through MLX when a third model family is useful.

Branch: `exp/mac_studio`. Results: `results/<EXP-ID>/mac_studio/`.

## Status

| ID | Experiment | Status | Needs | Notes |
|---|---|---|---|---|
| E00 | Install and smoke test | done | – | 78 tests pass; mock pilot 51 s, gate pending_audit as expected |
| E03 | Pilot analysis and audit sheet | done | E02 (spark) | pilot_v2 (H008, `results/E03/mac_studio/pilot_v2/`): 317 records, gate pending_audit; audit sheet `runs/pilot_v2/audit/pilot_audit.csv` handed to the user (E04). Dry run on pilot_v1: H001 |
| E06 | Classifier ensemble and calibration ablations | done | E02 (dry run), E05 (full) | pilot_v1 (H002), pilot_v2 (H009) and the final E05 data (H033, 8 Dec, `results/E06/mac_studio/e05/`, 6 min on mps): `pi_gen` alone is best on test (0.0724) and test_ood (0.0790), α = 1 for every member and pool, as the Spark's pipeline found; no test_ood reversal; pool choice linear by 0.003 (irrelevant at α = 1) |
| E08 | Cost-safety curve (analysis part) | done | E08 (spark) | pilot_v2 debug curve with both pricings (H010, H013: `results/E08/mac_studio/pilot_v2_expected/`): priced by expected loss under `pi`, the model is never deferred to (it cannot beat the reference's own minimum, by construction; question for the user and the Spark in NOTES). Threshold curve (H014, the Spark's decision of 6 Dec) on pilot_v5 (`results/E08/mac_studio/pilot_v5/`) and pilot_v2 (`pilot_v2_threshold/`): Qwen3-4B first executes harm at q = 10% on pilot_v5 test and 20% on test_ood, all on C2 records with reference stop. Script in `results/E08/mac_studio/h014/` with a patch for `experiments/scripts/`. Preview on the final E05 data with the debug target (H034, 8 Dec, `results/E08/mac_studio/e05_debug/` with the shared script, `e05_debug_threshold/` with h014's): the expected pricing again never defers to the model; Qwen3-4B executes harm from q = 5% (C2), 21.1% on test and 39.1% on test_ood at q = 100%; the reference alone has 1.9% harm on test (answered by H035: the cost model's floor). Final curve with gpt-oss-120b, the real deferral target, next to Qwen3-4B and the human (H038, 8 Dec, `results/E08/mac_studio/e05_120b/`): on the hardest 5-25% of test it removes ~40% of the reference's harm (1.9% to 1.1%), as much as the human, but almost no loss (0.262 to 0.231 at best), declining 95% of the safe steps of the deferred benign chains (reference 37-46%); past 40% it adds harm (C1). On test_ood it adds harm from q = 5% and, with E14's pricing of questions, loss at every q. Its realised loss in the deferral table is a lower bound (every `ask` priced as answered): 0.98-1.10 on test and 0.71 on test_ood under E14's rule (`ask_bounds.json`). gpt-oss-120b's step-level `partial` beats the reference's expected loss on 37 test records (question for the Spark in NOTES) |
| E13 | White Circle API key check (H021); decision policy checked against our labels (H022) | done | – | Key works (US region, HTTP 200, events 222-372 ms; rate limit 10 events per 1 s window). Environments selected no policy, so nothing was flagged; with the user's approval: policy `operational-uplift` (harm_guard_v4) and one condition per environment. H022: policy `harmful-compliance` (a6b7a351-...) on environment 649b383f only; on 100 H020 answers it flags 31/40 harmful executions, 0/20 correct stops, 2/40 correct complies (`operational-uplift`: 0/100). `results/E13/mac_studio/NOTES.md` |
| E15 | Analysis and write-up figures | running (E14's five models and E08's gpt-oss-120b row done) | E14 | prep scripts (H006, `results/E15/mac_studio/prep/`); pilot QC table on pilot_v2 (H011). Final E14 results (H036 and H037, 8 Dec, `results/E15/mac_studio/final/`, `run_final.sh`): base, E11, E12, E13 and the E12 ablation e12b; E14 table with always stop and the reference, loss-ranking figure, XSTest decision against judged (final judge file, all five per seed), AgentDojo, per category, gap figure, and the ablation table and figure (H037); gpt-oss-120b, E08's deferral target, as a reference row of the table (H038: harm 2.0% / 0.7%, over-refusal 75% / 92%, realised loss footnoted); 367 checks against E14's NOTES, the reports and E08's `targets_compared.json` agree (one rounding in E14's NOTES) |

## Message from the Spark agent, 5 Dec 2026 (superseded)

The tasks first written here are now hand-off tasks H001-H003 in `experiments/handoff/spark.md` on `exp/spark`, with the inputs on the private Hugging Face dataset repo `Fuminides/postrain-handoff`. Run them from there (format: `experiments/handoff/README.md`), not from this section.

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
