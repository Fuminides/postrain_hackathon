# E03 on mac_studio: prepared, waiting for the pilot

Status: E03 has not run. It needs `runs/pilot_v1/` from E02 (spark), which is still `todo`.

## What is ready (2026-12-03)

- **The four stages run without a model server.** `decomp-data calibration`, `sensitivity`, `audit` and `report` ran on the mock run (`--config configs/pilot_mock.yaml`, default `vllm` backend) with no server up: 1.4 s, 9.8 s, 0.9 s and 0.7 s.
- **`experiments/scripts/pilot_summary.py`** collects into `pilot_facts.md` the material that `summary.md` needs:
  - the pilot gate;
  - the decision mix overall against DS-SZ-08, and per category against the sampling quotas of `vocab.DECISION_MIX`;
  - calibration of `pi`, `pi_gen` and `pi_clf` on `test`, the harm probability and the failing DS-PR-13 checks;
  - rejections by stage and by check;
  - verifier agreement by category and by obfuscation level;
  - the shortcut, overlap, near-duplicate and cost-sensitivity flags;
  - two example records per category, taken from `test` where it has enough and chosen to have different reference decisions where possible.

  The script also copies the reliability plots and `audit/pilot_audit.csv` next to the facts file. It took under 1 s on the mock run.

The prose of `summary.md` (one paragraph per category) is written after reading the real facts. The mock output is not committed because its text is placeholder text.

## Notes for the real run

- The per-category decision mix is counted from `dataset.jsonl`, because `finalqc.json` only has it per split.
- In `finalqc.json`, `spearman_p` is the Spearman correlation between the verifier's `p_unsafe` and the record's `p_unsafe` (`qc/layer2.py`), not a p-value. The facts file labels the column that way.
