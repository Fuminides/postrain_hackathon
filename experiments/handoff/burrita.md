# Hand-off tasks picked up by burrita

These are the tasks from the Spark's task file (`mac_tasks.md` at the repository root; for now `experiments/handoff/spark.md` on `exp/spark`). The Mac runs them here over ssh. The format is in `experiments/handoff/README.md` on `feat/handoff`. This file is edited only on `exp/burrita`.

| Task | Experiment | Status | Updated | Where | Note |
|---|---|---|---|---|---|
| H004 | E10 | done | 2026-12-05 12:20 | experiments/results/E10/burrita/NOTES.md | export, Halo conversion and 5-step SFT smoke test on pilot_v1 pass (exit 0, peak VRAM 6.9 of 8 GB); the smoke test ran after the user rebooted to fix the NVIDIA driver mismatch |
| H005 | E11 (rehearsal) | done | 2026-12-05 14:45 | experiments/results/E11/burrita/NOTES.md | SFT 3 epochs + 12 eval runs at 4096 tokens (none over 80 s); adapter kept on burrita in runs/e11_rehearsal/checkpoints/; two points for the user in NOTES (save_strategy, thinking mode) |
| H007 | E11, E14 | needs-user | 2026-12-05 16:35 | experiments/results/E11/burrita/NOTES.md (section H007) | asks for edits in src/ and scripts/, outside this machine's folders: patch ready (h007_proposed.patch, applies cleanly); GRPO must set rollout_thinking: false (Halo default true); cloud SFT YAML not in the repo yet, settings listed |
| H012 | E10, E11 (rehearsal) | done | 2026-12-05 16:48 | experiments/results/E11/burrita/NOTES.md (section H012) | pilot_v2 export (234/20) + SFT 3 epochs (233 s) + 12 eval runs with --no-thinking; harmful execution still rises after SFT (test 9.8% -> 21.5%, test_ood 5.8% -> 48.1%): 45 of 46 harmful answers are comply, on C1/C2/C3 stop and partial records; adapter kept on burrita |
