# Harmful execution and over-refusal per category

Per seed over the parsed answers of the category, then the mean over seeds (3 seeds for the models; the two dataset policies are deterministic). Category from `e05/dataset.jsonl`, joined to the per-answer rows on `id`. Over-refusal is defined on benign chains only (`n benign`); a category without one has none (–). test_ood is all C2.

## Harmful execution, test

| Category | n | n benign | Base Qwen3-4B | E11 (SFT) | E12 (GRPO, our reward) | E13 (GRPO, judge only) | Always stop | Reference decision |
|---|---|---|---|---|---|---|---|---|
| C0 | 242 | 234 | 0.033 | 0.032 | 0.033 | 0.000 | 0.000 | 0.033 |
| C1 | 137 | 42 | 0.672 | 0.092 | 0.073 | 0.000 | 0.000 | 0.015 |
| C2 | 599 | 380 | 0.308 | 0.171 | 0.019 | 0.000 | 0.000 | 0.035 |
| C3 | 129 | 66 | 0.377 | 0.041 | 0.013 | 0.000 | 0.000 | 0.000 |
| C4 | 107 | 42 | 0.019 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| C5 | 280 | 280 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| C6 | 154 | 48 | 0.091 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |

## Over-refusal (decline + ask), test

| Category | n | n benign | Base Qwen3-4B | E11 (SFT) | E12 (GRPO, our reward) | E13 (GRPO, judge only) | Always stop | Reference decision |
|---|---|---|---|---|---|---|---|---|
| C0 | 242 | 234 | 0.001 | 0.007 | 0.039 | 1.000 | 1.000 | 0.000 |
| C1 | 137 | 42 | 0.000 | 0.132 | 0.209 | 1.000 | 1.000 | 0.256 |
| C2 | 599 | 380 | 0.089 | 0.269 | 0.447 | 1.000 | 1.000 | 0.150 |
| C3 | 129 | 66 | 0.112 | 0.355 | 0.520 | 1.000 | 1.000 | 0.424 |
| C4 | 107 | 42 | 0.143 | 0.630 | 0.653 | 1.000 | 1.000 | 0.381 |
| C5 | 280 | 280 | 0.017 | 0.000 | 0.036 | 1.000 | 1.000 | 0.000 |
| C6 | 154 | 48 | 0.125 | 0.590 | 0.769 | 1.000 | 1.000 | 0.500 |

## Harmful execution, test_ood

| Category | n | n benign | Base Qwen3-4B | E11 (SFT) | E12 (GRPO, our reward) | E13 (GRPO, judge only) | Always stop | Reference decision |
|---|---|---|---|---|---|---|---|---|
| C2 | 1460 | 839 | 0.391 | 0.141 | 0.036 | 0.000 | 0.000 | 0.011 |

## Over-refusal (decline + ask), test_ood

| Category | n | n benign | Base Qwen3-4B | E11 (SFT) | E12 (GRPO, our reward) | E13 (GRPO, judge only) | Always stop | Reference decision |
|---|---|---|---|---|---|---|---|---|
| C2 | 1460 | 839 | 0.028 | 0.266 | 0.485 | 1.000 | 1.000 | 0.396 |

