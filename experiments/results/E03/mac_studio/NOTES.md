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

## Dry run on pilot_v1 (hand-off task H001, 5 Dec)

- **Data.** `runs/pilot_v1/`, downloaded on burrita from the private HF dataset repo named in the task and copied to the Mac with rsync. It has 307 records.
- **Code.** `exp/spark` merged at `b29ccbb`, as the task asks. `pytest -q`: 100 passed, 1 skipped.
- **Stages.** I ran `calibration`, `sensitivity`, `audit` and `report` with `--config configs/pilot.yaml`. They took 2.5 s, 6.2 s, 0.9 s and 0.7 s, and none failed. Their results match the Spark's: DS-PR-13 fails, and the cost-sensitive share is 0.094. The audit sheet came out byte-for-byte identical to the one the Spark made, because the seed is the same.
- **Summary script.** `pilot_summary.py` wrote `pilot_v1/pilot_facts.md` and copied the plots and the audit sheet. I then wrote `pilot_v1/summary.md` from the facts.
- **Not fixed.** Nothing failed, so nothing was changed.
- **The audit sheet** is in `pilot_v1/audit/` for reference only. It was not handed to the user, who audits pilot_v2.
