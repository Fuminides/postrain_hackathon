# Hand-off tasks picked up by burrita

These are the tasks from the Spark's task file (`mac_tasks.md` at the repository root; for now `experiments/handoff/spark.md` on `exp/spark`). The Mac runs them here over ssh. The format is in `experiments/handoff/README.md` on `feat/handoff`. This file is edited only on `exp/burrita`.

| Task | Experiment | Status | Updated | Where | Note |
|---|---|---|---|---|---|
| H004 | E10 | done | 2026-12-05 12:20 | experiments/results/E10/burrita/NOTES.md | export, Halo conversion and 5-step SFT smoke test on pilot_v1 pass (exit 0, peak VRAM 6.9 of 8 GB); the smoke test ran after the user rebooted to fix the NVIDIA driver mismatch |
| H005 | E11 (rehearsal) | done | 2026-12-05 14:45 | experiments/results/E11/burrita/NOTES.md | SFT 3 epochs + 12 eval runs at 4096 tokens (none over 80 s); adapter kept on burrita in runs/e11_rehearsal/checkpoints/; two points for the user in NOTES (save_strategy, thinking mode) |
