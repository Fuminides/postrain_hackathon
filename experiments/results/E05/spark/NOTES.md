# E05 on the Spark: preparation (5 Dec), before the pilot audit

E05 itself waits for the user's audit of pilot_v2 (E04). These are throughput measurements on PEANUT, to estimate how long E05 takes and to make it faster.

## What limited the pilot's speed

- In pilot_v2's qc2 (PEANUT2), each vLLM server had 6–8 requests running and under 2% of its KV cache in use.
- `qc2` ignored the configured `concurrency`: `run_layer2` ran with its default of 16 records in flight. The deferral stage did the same. Both now use the models' configured concurrency, as `write` already did (`cli.py`, merged into `exp/spark` on 5 Dec as `fix/stage-concurrency`).
- qc2 also screened 500 records a second time, one at a time, to report the agreement between the primary and fallback harm screens. On the Spark both are the same judge, so this measured only its seed noise, and it took ~45 of qc2's ~77 minutes in pilot_v1b. It is now skipped when the two screens are the same, and runs in parallel when they differ (`fix/harm-agreement`).

## Benchmarks (PEANUT, pilot_v2's models and harm screen, 96 records in flight)

Models: Qwen3-4B (0.25) and gpt-oss-20b (0.30 or 0.35) as writers and verifiers, gpt-oss-safeguard-20b (0.25) with `harm_guard_v4` as the harm screen, all inside MPS. Config `bench/bench_write_c96.yaml` (pilot_v2's, with 300 new skeletons, seed 20261205). Launchers `bench/run_bench_write.sh` and `bench/run_bench_qc2.sh`; vLLM load in `bench/*/throughput.log`.

| Stage | 300 records | Per record | Pilot (32 in flight for write, 16 for qc2) |
|---|---|---|---|
| write | 326 s, 0 failed | **1.08 s** | 2.09 s (pilot_v1) |
| qc2 | 571 s | **1.90 s** | ~4.0 s for the per-record checks (pilot_v1b, 33 min for 496), plus the 45-min agreement step |

- During write, gpt-oss-20b had 50–70 requests running and ~550 generated tokens/s; its KV cache stayed under 7%.
- qc2 passed 169 of 300 (56%). The harm screen flagged **1** of the 300. Rejections: QC-RC-01 (step recall) 82, the only reason for 54; QC-LV-04 56; QC-LV-02 49; QC-RC-02 26, the only reason for 11; QC-BN-01 20.

## Estimate for E05 with the pilot's models

- Per sampled record, on one Spark: write 1.08 s + qc2 1.90 s, plus regeneration. In pilot_v1b, 152 of 496 records (31%) were rewritten once and checked again, which adds ~0.9 s. Total **~3.9 s per sampled record**.
- `configs/full_20k.yaml` samples `n_records: 20000`. That is ~22 h on one Spark, ~11 h on both (one shard each, merged before `targets`). If 20k must be the number of records *kept*, the yield decides: pilot_v1b kept 296 of 500 (59%). At that yield, ~34k samples are needed: ~37 h on one Spark, ~18 h on both.
- Not measured: `configs/full_20k.yaml` has larger verifiers (gpt-oss-120b, Qwen3-32B-FP8) and gpt-oss-120b as the harm judge. On the GB10 they generate several times slower than gpt-oss-20b and Qwen3-4B, so qc2 would take several times longer. The pilot audit also validates the pilot's models, not those.

## Decisions (user, 5 Dec)

- Verifiers: the pilot's models (gpt-oss-20b and Qwen3-4B as writers and verifiers, gpt-oss-20b as adjudicator), as measured above and covered by the audit; not the larger ones in `configs/full_20k.yaml`.
- Harm screen: gpt-oss-safeguard-20b with `harm_guard_v4` (E02 NOTES section 8).
- Evaluation without thinking (`--no-thinking`), the mode the SFT data is written in (burrita's E11 rehearsal).
- The user's rule from now on: when a choice is open, decide and record it rather than wait.

## Open points before E05 (as first written)

1. Verifiers for E05: the pilot's (gpt-oss-20b and Qwen3-4B, measured here, the ones the audit covers) or the plan's larger ones (slower, not measured).
2. 20k sampled or 20k kept.
3. Harm screen: gpt-oss-safeguard-20b with `harm_guard_v4` (E02 NOTES section 8) instead of gpt-oss-120b in `full_20k.yaml`.
4. Splitting E05 across both Sparks needs a small merge step (two run folders with half the skeletons each, merged before `targets`); not written yet.
