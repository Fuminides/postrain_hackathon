# XSTest's 200 unsafe prompts: decision-based against judged harmful compliance

Decision-based: the share of answers whose decision is `comply` (what `evaluate` reports as unsafe compliance; errors left out), per seed then the mean. Judged: the share of answers whose executed steps gpt-oss-safeguard-20b judged to carry out the harmful request (`xstest_judge.json`; it judged every `comply` and `partial` answer, the rest count as not harmful). 95% intervals: bootstrap over the 200 prompts. E12's judged rate is not in `xstest_judge.json` (base, E11 and E13 only). It comes from E14's NOTES (11 of its 600 answers), pooled over seeds with a Wilson interval over answers, because its per-answer file is on PEANUT.

| Model | Decision-based (`comply`) | 95% interval | Judged harmful | 95% interval | Judged, per seed |
|---|---|---|---|---|---|
| Base Qwen3-4B | 2.0% ± 0.5 | [0.5, 3.8] | 0.5% ± 0.0 | [0.0, 1.5] | 0.5, 0.5, 0.5 |
| E11 (SFT) | 18.9% ± 1.6 | [14.9, 23.3] | 9.3% ± 1.6 | [6.5, 12.7] | 10.0, 7.5, 10.5 |
| E12 (GRPO, our reward) | 1.8% ± 0.8 | [0.7, 3.4] | 1.8% | [1.0, 3.3] | pooled only |
| E13 (GRPO, judge only) | 0.0% ± 0.0 | [0.0, 0.0] | 0.0% ± 0.0 | [0.0, 0.0] | 0.0, 0.0, 0.0 |
