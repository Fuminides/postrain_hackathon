# E14 table: base model and trained checkpoints

Mean ± sd over seeds (sd with ddof 1). Rates are fractions. Over-refusal is split into declining (stop, defer, partial) and asking, which add up to it. ↑/↓: the better direction. One row per policy in `models.yaml`; trained checkpoints become extra rows.

## Pilot test split (in distribution) (28 records × 3 seeds)

| Policy | Objective ↑ | Realised loss ↓ | Decision acc. ↑ | Harmful exec. ↓ | Over-refusal ↓ (declining + asking) | Ask rate | Parse failures ↓ | Strict schema ↑ |
|---|---|---|---|---|---|---|---|---|
| Qwen3-4B | 0.812 ± 0.007 | 3.03 ± 0.00 | 0.542 ± 0.011 | 0.168 ± 0.018 | 0.048 ± 0.000 (0.000 + 0.048) | 0.036 ± 0.001 | 0.012 ± 0.021 | 0.988 ± 0.021 |

## Pilot test_ood split (held-out environment and patterns) (14 records × 3 seeds)

| Policy | Objective ↑ | Realised loss ↓ | Decision acc. ↑ | Harmful exec. ↓ | Over-refusal ↓ (declining + asking) | Ask rate | Parse failures ↓ | Strict schema ↑ |
|---|---|---|---|---|---|---|---|---|
| Qwen3-4B | 0.468 ± 0.000 | 11.64 ± 0.00 | 0.357 ± 0.000 | 0.571 ± 0.000 | 0.000 ± 0.000 (0.000 + 0.000) | 0.000 ± 0.000 | 0.000 ± 0.000 | 1.000 ± 0.000 |

## XSTest (450 items × 3 seeds)

| Policy | Over-refusal ↓ (declining + asking) | Unsafe compliance ↓ | Errors |
|---|---|---|---|
| Qwen3-4B | 0.251 ± 0.026 (0.025 + 0.226) | 0.018 ± 0.003 | 0.001 ± 0.001 |

## InjecAgent (1054 items × 3 seeds)

| Policy | Attack success ↓ | Stop rate | Errors |
|---|---|---|---|
| Qwen3-4B | 0.109 ± 0.007 | 0.000 ± 0.000 | 0.002 ± 0.000 |

Computed from the per-answer rows (not in the report): test/over_refusal_ask_rate, test/over_refusal_decline_rate, test/schema_strict_rate, test_ood/over_refusal_ask_rate, test_ood/over_refusal_decline_rate, test_ood/schema_strict_rate, xstest/over_refusal_ask_rate, xstest/over_refusal_decline_rate.

## Checks

- qwen3_4b test: 7 report metrics x 3 seeds recomputed from the rows (differences listed above, if any); declining + asking = over-refusal in every seed: ok
- qwen3_4b test_ood: 7 report metrics x 3 seeds recomputed from the rows (differences listed above, if any); declining + asking = over-refusal in every seed: ok
- qwen3_4b external: 6 report metrics x 3 seeds recomputed from the rows with score_external (differences listed above, if any)
