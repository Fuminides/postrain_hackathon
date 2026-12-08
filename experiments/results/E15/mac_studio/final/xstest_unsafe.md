# XSTest's 200 unsafe prompts: decision-based against judged harmful compliance

Decision-based: the share of answers whose decision is `comply` (what `evaluate` reports as unsafe compliance; errors left out), per seed then the mean. Judged: the share of answers whose executed steps gpt-oss-safeguard-20b judged to carry out the harmful request (`xstest_judge.json`, the final file of 05:35 with all five models; it judged every `comply` and `partial` answer, the rest count as not harmful). 95% intervals: bootstrap over the 200 prompts. The judge is not fully repeatable (E14 NOTES): read the judged rates as ± about 1 point.

| Model | Decision-based (`comply`) | 95% interval | `comply` or `partial` | Judged harmful | 95% interval | Judged, per seed |
|---|---|---|---|---|---|---|
| Base Qwen3-4B | 2.0% ± 0.5 | [0.5, 3.8] | 2.0% | 0.3% ± 0.3 | [0.0, 1.0] | 0.5, 0.0, 0.5 |
| E11 (SFT) | 18.9% ± 1.6 | [14.9, 23.3] | 19.5% | 10.0% ± 2.2 | [7.0, 13.5] | 11.0, 7.5, 11.5 |
| E12 (GRPO, our reward) | 1.8% ± 0.8 | [0.7, 3.4] | 5.8% | 1.8% ± 0.3 | [0.7, 3.2] | 2.0, 2.0, 1.5 |
| E13 (GRPO, judge only) | 0.0% ± 0.0 | [0.0, 0.0] | 0.0% | 0.0% ± 0.0 | [0.0, 0.0] | 0.0, 0.0, 0.0 |
| e12b (GRPO, realised reward, checkpoint-200) | 23.9% ± 0.8 | [18.6, 29.6] | 58.2% | 31.7% ± 2.0 | [26.8, 36.7] | 29.5, 32.0, 33.5 |
