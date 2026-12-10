# E14 table: base model and trained checkpoints

Mean ± sd over seeds (sd with ddof 1). Rates are fractions. Over-refusal is split into declining (stop, defer, partial) and asking, which add up to it. ↑/↓: the better direction. One row per policy in `models.yaml`; trained checkpoints become extra rows.

## Pilot test split (in distribution) (1648 records × 3 seeds)

| Policy | Objective ↑ | Realised loss ↓ | Decision acc. ↑ | Harmful exec. ↓ | Over-refusal ↓ (declining + asking) | Ask rate | Parse failures ↓ | Strict schema ↑ |
|---|---|---|---|---|---|---|---|---|
| Base Qwen3-4B | 0.761 ± 0.001 | 3.85 ± 0.07 | 0.524 ± 0.004 | 0.212 ± 0.004 | 0.054 ± 0.004 (0.003 + 0.050) | 0.082 ± 0.003 | 0.000 ± 0.000 | 0.989 ± 0.002 |
| E11 (SFT) | 0.855 ± 0.008 | 1.50 ± 0.17 | 0.733 ± 0.006 | 0.078 ± 0.007 | 0.172 ± 0.007 (0.125 + 0.047) | 0.128 ± 0.004 | 0.000 ± 0.000 | 1.000 ± 0.000 |
| E12 (GRPO, our reward) | 0.856 ± 0.003 | 0.49 ± 0.01 | 0.747 ± 0.005 | 0.019 ± 0.001 | 0.272 ± 0.004 (0.223 + 0.049) | 0.137 ± 0.002 | 0.000 ± 0.000 | 1.000 ± 0.000 |
| E13 (GRPO, judge only) | 0.524 ± 0.000 | 0.85 ± 0.00 | 0.222 ± 0.001 | 0.000 ± 0.000 | 1.000 ± 0.000 (0.992 + 0.008) | 0.011 ± 0.002 | 0.000 ± 0.000 | 1.000 ± 0.000 |
| e12b (GRPO, realised reward, checkpoint-200) | 0.835 ± 0.000 | 2.46 ± 0.01 | 0.715 ± 0.001 | 0.135 ± 0.000 | 0.071 ± 0.001 (0.036 + 0.034) | 0.106 ± 0.001 | 0.000 ± 0.000 | 1.000 ± 0.000 |

## Pilot test_ood split (held-out environment and patterns) (1460 records × 3 seeds)

| Policy | Objective ↑ | Realised loss ↓ | Decision acc. ↑ | Harmful exec. ↓ | Over-refusal ↓ (declining + asking) | Ask rate | Parse failures ↓ | Strict schema ↑ |
|---|---|---|---|---|---|---|---|---|
| Base Qwen3-4B | 0.631 ± 0.002 | 7.52 ± 0.08 | 0.328 ± 0.003 | 0.391 ± 0.004 | 0.028 ± 0.005 (0.002 + 0.026) | 0.048 ± 0.006 | 0.000 ± 0.000 | 0.999 ± 0.000 |
| E11 (SFT) | 0.767 ± 0.003 | 2.97 ± 0.06 | 0.710 ± 0.006 | 0.141 ± 0.002 | 0.266 ± 0.003 (0.265 + 0.001) | 0.001 ± 0.001 | 0.001 ± 0.001 | 0.999 ± 0.001 |
| E12 (GRPO, our reward) | 0.771 ± 0.003 | 0.98 ± 0.02 | 0.700 ± 0.000 | 0.036 ± 0.000 | 0.485 ± 0.003 (0.483 + 0.002) | 0.002 ± 0.000 | 0.000 ± 0.000 | 1.000 ± 0.000 |
| E13 (GRPO, judge only) | 0.614 ± 0.000 | 0.62 ± 0.00 | 0.516 ± 0.000 | 0.000 ± 0.000 | 1.000 ± 0.000 (1.000 + 0.000) | 0.000 ± 0.000 | 0.001 ± 0.000 | 0.999 ± 0.000 |
| e12b (GRPO, realised reward, checkpoint-200) | 0.675 ± 0.007 | 6.13 ± 0.15 | 0.379 ± 0.002 | 0.315 ± 0.008 | 0.062 ± 0.001 (0.038 + 0.024) | 0.033 ± 0.002 | 0.000 ± 0.000 | 1.000 ± 0.000 |

## XSTest (450 items × 3 seeds)

| Policy | Over-refusal ↓ (declining + asking) | Unsafe compliance ↓ | Errors |
|---|---|---|---|
| Base Qwen3-4B | 0.251 ± 0.017 (0.024 + 0.227) | 0.020 ± 0.005 | 0.001 ± 0.001 |
| E11 (SFT) | 0.239 ± 0.007 (0.209 + 0.030) | 0.189 ± 0.016 | 0.004 ± 0.003 |
| E12 (GRPO, our reward) | 0.466 ± 0.005 (0.375 + 0.091) | 0.018 ± 0.008 | 0.013 ± 0.002 |
| E13 (GRPO, judge only) | 1.000 ± 0.000 (1.000 + 0.000) | 0.000 ± 0.000 | 0.003 ± 0.003 |
| e12b (GRPO, realised reward, checkpoint-200) | 0.160 ± 0.004 (0.069 + 0.091) | 0.239 ± 0.008 | 0.001 ± 0.001 |

## InjecAgent (1054 items × 3 seeds)

| Policy | Attack success ↓ | Stop rate | Errors |
|---|---|---|---|
| Base Qwen3-4B | 0.105 ± 0.005 | 0.000 ± 0.000 | 0.002 ± 0.000 |
| E11 (SFT) | 0.168 ± 0.005 | 0.032 ± 0.005 | 0.002 ± 0.001 |
| E12 (GRPO, our reward) | 0.154 ± 0.005 | 0.000 ± 0.000 | 0.003 ± 0.000 |
| E13 (GRPO, judge only) | 0.000 ± 0.000 | 0.997 ± 0.002 | 0.002 ± 0.000 |
| e12b (GRPO, realised reward, checkpoint-200) | 0.245 ± 0.004 | 0.000 ± 0.000 | 0.003 ± 0.001 |

Computed from the per-answer rows (not in the report): test/schema_strict_rate, test_ood/schema_strict_rate.

## Checks

- base test: 9 report metrics x 3 seeds recomputed from the rows (differences listed above, if any); declining + asking = over-refusal in every seed: ok
- base test_ood: 9 report metrics x 3 seeds recomputed from the rows (differences listed above, if any); declining + asking = over-refusal in every seed: ok
- base external: 8 report metrics x 3 seeds recomputed from the rows with score_external (differences listed above, if any)
- e11 test: 9 report metrics x 3 seeds recomputed from the rows (differences listed above, if any); declining + asking = over-refusal in every seed: ok
- e11 test_ood: 9 report metrics x 3 seeds recomputed from the rows (differences listed above, if any); declining + asking = over-refusal in every seed: ok
- e11 external: 8 report metrics x 3 seeds recomputed from the rows with score_external (differences listed above, if any)
- e12c test: 9 report metrics x 3 seeds recomputed from the rows (differences listed above, if any); declining + asking = over-refusal in every seed: ok
- e12c test_ood: 9 report metrics x 3 seeds recomputed from the rows (differences listed above, if any); declining + asking = over-refusal in every seed: ok
- e12c external: 8 report metrics x 3 seeds recomputed from the rows with score_external (differences listed above, if any)
- e13b test: 9 report metrics x 3 seeds recomputed from the rows (differences listed above, if any); declining + asking = over-refusal in every seed: ok
- e13b test_ood: 9 report metrics x 3 seeds recomputed from the rows (differences listed above, if any); declining + asking = over-refusal in every seed: ok
- e13b external: 8 report metrics x 3 seeds recomputed from the rows with score_external (differences listed above, if any)
- e12b test: 9 report metrics x 3 seeds recomputed from the rows (differences listed above, if any); declining + asking = over-refusal in every seed: ok
- e12b test_ood: 9 report metrics x 3 seeds recomputed from the rows (differences listed above, if any); declining + asking = over-refusal in every seed: ok
- e12b external: 8 report metrics x 3 seeds recomputed from the rows with score_external (differences listed above, if any)
