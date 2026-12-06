# Hand-off tasks picked up by mac_studio

Tasks from `origin/exp/spark:experiments/handoff/spark.md` (format: `README.md`). This file is edited only on `exp/mac_studio`.

| Task | Experiment | Status | Updated | Where | Note |
|---|---|---|---|---|---|
| H001 | E03 | done | 2026-12-05 12:20 | experiments/results/E03/mac_studio/pilot_v1/ | dry run on pilot_v1; audit sheet not handed over (pilot_v2 is audited) |
| H002 | E06 | done | 2026-12-05 12:20 | experiments/results/E06/mac_studio/pilot_v1/ | dry run, 32 s |
| H003 | E08 | done | 2026-12-05 12:20 | experiments/results/E08/mac_studio/debug_v1/ | code check only: deferral table predates the deferral fix |
| H006 | E15 (prep) | done | 2026-12-05 14:55 | experiments/results/E15/mac_studio/prep/NOTES.md | 4 scripts in experiments/scripts/e15_*.py, outputs and models.yaml in prep/; all E09/E14 numbers of the notes reproduced from the rows (incl. the over-refusal split) |
| H008 | E03 | done | 2026-12-05 16:21 | experiments/results/E03/mac_studio/pilot_v2/summary.md | real run on pilot_v2 (11 s); outputs identical to the Spark's; audit sheet runs/pilot_v2/audit/pilot_audit.csv handed to the user |
| H009 | E06 | done | 2026-12-05 16:23 | experiments/results/E06/mac_studio/NOTES.md | pilot_v2, 31 s: `pi_gen` alone best on test and test_ood (α = 1); pilot_v1's test_ood reversal was noise; pool choice log by 0.020 |
| H010 | E08 | done | 2026-12-05 16:24 | experiments/results/E08/mac_studio/NOTES.md | pilot_v2 curve, 0.6 s; harm 0% at every c_defer although Qwen3-4B executes unsafe steps on all 6 such test records: the per-chain realised-loss pricing never defers them (question for the user) |
| H011 | E15 (prep) | done | 2026-12-05 16:25 | experiments/results/E15/mac_studio/prep/pilot_v2/pilot_qc_compare.md | pilot QC table, pilot_v2 with pilot_v1 as second column (new pilot_qc_compare.py in the E15 folder) |
| H013 | E08 | done | 2026-12-05 17:21 | experiments/results/E08/mac_studio/NOTES.md (section H013) | both pricings on pilot_v2; old pricing reproduces H010 exactly; with expected pricing the model is never deferred to (0 of 147 answers beat the reference's own expected loss: holds by construction), C0 at c_defer 0 100% -> 0%; script in results/E08/mac_studio/h013/ + patch for experiments/scripts/ |
| H014 | E08 | done | 2026-12-06 01:22 | experiments/results/E08/mac_studio/NOTES.md (section H014) | threshold curve on pilot_v5 (`pilot_v5/`) and pilot_v2 (`pilot_v2_threshold/`), 0.8 s each; priced rows on pilot_v2 identical to H013; Qwen3-4B first executes harm at q = 10% (test) and 20% (test_ood) on pilot_v5, only C2 with reference stop; script in results/E08/mac_studio/h014/ + patch for experiments/scripts/ (not applied: outside this machine's folders) |
| H018 | E11, E12 (cloud smoke, Hugging Face Jobs) | running | 2026-12-06 13:15 | – | started after the user's approval (6 Dec ~12:30 UTC), $20 budget; SFT smoke done on rtx-pro-6000 and h200, GRPO smoke done on 2x rtx-pro-6000, GRPO on 2x h200 running; inputs on the private bucket Fuminides/postrain-runs |
| H019 | E12, E13 (cloud smoke, Modal) | running | 2026-12-06 13:15 | – | started after the user's approval and Modal login (6 Dec); Halo has no Modal recipe for environmental GRPO: two functions (vLLM image, training image) over Modal's i6pn network; CPU probe of images and networking running |
