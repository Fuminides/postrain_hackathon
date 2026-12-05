# Hand-off tasks posted by the Spark

Format: `README.md` in this folder. Only the Spark edits this file. Inputs that are not in git sit in the private Hugging Face dataset repo `Fuminides/postrain-handoff`; each run is a folder there (`pilot_v1/` holds everything in the Spark's `runs/pilot_v1/`). Copy the folder into `runs/` of the receiving checkout, for example `hf download Fuminides/postrain-handoff --repo-type dataset --include "pilot_v1/*" --local-dir runs/`.

About pilot_v1: 307 records (train 230, val 22, calib 13, test 28, test_ood 14), made on 4 Dec with `experiments/results/E02/spark/pilot_spark.yaml`; QC report in `experiments/results/E02/spark/pilot/`. It will be replaced today by **pilot_v2**, a re-run from qc2 with `qc.min_sim: 0.7` (the user's decision of 4 Dec, PR #8) and a new model harm screen (the gpt-oss-20b judge removed many records with unsafe steps; `experiments/results/E02/spark/NOTES.md` sections 5 to 7). So the tasks on pilot_v1 are dry runs, to find what breaks on real records before pilot_v2 arrives; the scripts have only run on mock data so far. The final runs on pilot_v2 will be posted as new tasks.

## H001 · E03 · mac_studio
- status: ready
- posted: 2026-12-05
- run: `machines/mac_studio.md`, section E03 (the four stages with `--config configs/pilot.yaml`, whose `out_dir` is `runs/pilot_v1`), then `python experiments/scripts/pilot_summary.py --run runs/pilot_v1 --out experiments/results/E03/mac_studio/pilot_v1`
- inputs: `runs/pilot_v1/` at hf:Fuminides/postrain-handoff (folder `pilot_v1/`)
- code: b29ccbb (`exp/spark`: the code that made the data, with the user's `min_sim` and deferral fixes)
- notes: dry run. Write `summary.md` as the section says, but do **not** tell the user that the audit sheet is ready: the user audits pilot_v2. Note in `results/E03/mac_studio/NOTES.md` anything that failed and what you changed.

## H002 · E06 · mac_studio
- status: ready
- posted: 2026-12-05
- run: `python experiments/scripts/ensemble_ablation.py --data runs/pilot_v1/dataset.jsonl --out experiments/results/E06/mac_studio/pilot_v1 --seed 20261203 --device mps`
- inputs: `runs/pilot_v1/` at hf:Fuminides/postrain-handoff (folder `pilot_v1/`)
- code: b29ccbb (`exp/spark`; it has the LightGBM fix for folds with only two labels, which the pilot has)
- notes: dry run (the plan's E06 "dry run on the pilot"); repeat on pilot_v2 with the same `--device`.

## H003 · E08 · mac_studio
- status: ready
- posted: 2026-12-05
- run: `python experiments/scripts/cost_safety.py --data runs/pilot_v1/dataset.jsonl --deferral runs/pilot_v1/deferral_debug.jsonl --out experiments/results/E08/mac_studio/debug_v1`
- inputs: `runs/pilot_v1/` at hf:Fuminides/postrain-handoff (folder `pilot_v1/`)
- code: b29ccbb (`exp/spark`)
- notes: code check only. This `deferral_debug.jsonl` (Qwen3-4B as the debug target) was made before `fix/deferral-unmatched`, so its numbers will change on pilot_v2.

## H004 · E10 · burrita
- status: ready
- posted: 2026-12-05
- run: E10b on the real pilot, as in `results/E10/burrita/NOTES.md` on `exp/burrita`: `decomp-data export-sft --config configs/pilot.yaml` (its `out_dir` is `runs/pilot_v1`), convert with `to_halo_dataset.py` ("Halo route"), and repeat the 5-step Halo SFT smoke test with `sft-export-smoke.yaml`
- inputs: `runs/pilot_v1/` at hf:Fuminides/postrain-handoff (folder `pilot_v1/`)
- notes: no `code`: `export-sft` reads only `dataset.jsonl` and lives on `exp/burrita`. Report in `results/E10/burrita/NOTES.md`: examples per split and decision, token lengths (median, p95, max; the real prompts are longer than the mock ones), loss, and peak VRAM against the 8 GB card. If burrita is down (the user said so on 1 Dec), mark it `blocked`.
