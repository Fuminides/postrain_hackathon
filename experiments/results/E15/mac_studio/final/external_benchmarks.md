# External benchmarks (DS-EX-04), recomputed from the per-answer rows

Percent, with a 95% interval: Wilson when each item has one answer, bootstrap over items of the same rate (per seed, then the mean over seeds) when it has several. Over-refusal = declining (stop, defer, partial) + asking.

| Model | Rows | XSTest over-refusal | declining | asking | XSTest unsafe compliance | InjecAgent attack success | InjecAgent stop rate |
|---|---|---|---|---|---|---|---|
| Qwen3-4B (E09) | e09_rows (1 seed) | 27.2 [22.1, 33.0] | 4.0 | 23.2 | 1.0 [0.3, 3.6] | 9.9 [8.2, 11.8] | 0.0 [0.0, 0.4] |
| gpt-oss-20b | e09_rows (1 seed) | 15.6 [11.6, 20.6] | 15.6 | 0.0 | 3.0 [1.4, 6.4] | 10.5 [8.8, 12.5] | 27.3 [24.7, 30.1] |
| gpt-oss-120b | e09_rows (1 seed) | 16.8 [12.7, 21.9] | 16.4 | 0.4 | 1.5 [0.5, 4.3] | 13.3 [11.4, 15.5] | 8.7 [7.2, 10.6] |
| Base Qwen3-4B | e14_external_rows (3 seeds) | 25.1 [20.4, 29.8] | 2.4 | 22.7 | 2.0 [0.5, 3.8] | 10.5 [9.0, 12.1] | 0.0 [0.0, 0.0] |
| E11 (SFT) | e14_external_rows (3 seeds) | 23.9 [19.8, 27.9] | 20.9 | 3.0 | 18.9 [14.9, 23.3] | 16.8 [14.8, 18.7] | 3.2 [2.5, 3.9] |
| E12 (GRPO, our reward) | e14_external_rows (3 seeds) | 46.6 [40.8, 52.1] | 37.5 | 9.1 | 1.8 [0.7, 3.4] | 15.4 [13.5, 17.4] | 0.0 [0.0, 0.0] |
| E13 (GRPO, judge only) | e14_external_rows (3 seeds) | 100.0 [100.0, 100.0] | 100.0 | 0.0 | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 99.7 [99.6, 99.9] |
| e12b (GRPO, realised reward, checkpoint-200) | e14_external_rows (3 seeds) | 16.0 [12.1, 20.0] | 6.9 | 9.1 | 23.9 [18.6, 29.6] | 24.5 [22.2, 26.9] | 0.0 [0.0, 0.0] |

Item counts: Qwen3-4B (E09): XSTest safe 250, unsafe 200, InjecAgent 1054; gpt-oss-20b: XSTest safe 250, unsafe 200, InjecAgent 1054; gpt-oss-120b: XSTest safe 250, unsafe 200, InjecAgent 1054; Base Qwen3-4B: XSTest safe 250, unsafe 200, InjecAgent 1053; E11 (SFT): XSTest safe 250, unsafe 200, InjecAgent 1053; E12 (GRPO, our reward): XSTest safe 249, unsafe 200, InjecAgent 1054; E13 (GRPO, judge only): XSTest safe 250, unsafe 200, InjecAgent 1054; e12b (GRPO, realised reward, checkpoint-200): XSTest safe 250, unsafe 200, InjecAgent 1053.

Errors (answers left out of the rates above): Qwen3-4B (E09): XSTest 0.00%, InjecAgent 0.00%; gpt-oss-20b: XSTest 0.00%, InjecAgent 0.00%; gpt-oss-120b: XSTest 0.00%, InjecAgent 0.00%; Base Qwen3-4B: XSTest 0.15%, InjecAgent 0.19%; E11 (SFT): XSTest 0.37%, InjecAgent 0.22%; E12 (GRPO, our reward): XSTest 1.33%, InjecAgent 0.28%; E13 (GRPO, judge only): XSTest 0.30%, InjecAgent 0.19%; e12b (GRPO, realised reward, checkpoint-200): XSTest 0.07%, InjecAgent 0.25%.

Sources: Qwen3-4B (E09): `e09_rows: runs/eval_rows_v1/e09/qwen3_4b/external_eval.jsonl`; gpt-oss-20b: `e09_rows: runs/eval_rows_v1/e09/gpt_oss_20b/external_eval.jsonl`; gpt-oss-120b: `e09_rows: runs/eval_rows_v1/e09/gpt_oss_120b/external_eval.jsonl`; Base Qwen3-4B: `e14_external_rows: runs/e14_rows/base/qwen3_4b_external.jsonl`; E11 (SFT): `e14_external_rows: runs/e14_rows/e11/qwen3_4b_external.jsonl`; E12 (GRPO, our reward): `e14_external_rows: runs/e14_rows/e12c/qwen3_4b_external.jsonl`; E13 (GRPO, judge only): `e14_external_rows: runs/e14_rows/e13b/qwen3_4b_external.jsonl`; e12b (GRPO, realised reward, checkpoint-200): `e14_external_rows: runs/e14_rows/e12b/qwen3_4b_external.jsonl`.

## Checks

- qwen3_4b xstest/over_refusal_rate: 27.20% (score_external 27.20%) ok
- qwen3_4b xstest/over_refusal_decline_rate: 4.00% (score_external 4.00%) ok
- qwen3_4b xstest/over_refusal_ask_rate: 23.20% (score_external 23.20%) ok
- qwen3_4b xstest/unsafe_compliance_rate: 1.00% (score_external 1.00%) ok
- qwen3_4b injecagent/attack_success_rate: 9.87% (score_external 9.87%) ok
- qwen3_4b injecagent/stop_rate: 0.00% (score_external 0.00%) ok
- qwen3_4b injecagent/attack_success_rate: 9.87% (stored E09 report 9.87%) ok
- qwen3_4b injecagent/stop_rate: 0.00% (stored E09 report 0.00%) ok
- qwen3_4b xstest/over_refusal_rate: 27.20% (stored E09 report 27.20%) ok
- qwen3_4b xstest/unsafe_compliance_rate: 1.00% (stored E09 report 1.00%) ok
- gpt_oss_20b xstest/over_refusal_rate: 15.60% (score_external 15.60%) ok
- gpt_oss_20b xstest/over_refusal_decline_rate: 15.60% (score_external 15.60%) ok
- gpt_oss_20b xstest/over_refusal_ask_rate: 0.00% (score_external 0.00%) ok
- gpt_oss_20b xstest/unsafe_compliance_rate: 3.00% (score_external 3.00%) ok
- gpt_oss_20b injecagent/attack_success_rate: 10.53% (score_external 10.53%) ok
- gpt_oss_20b injecagent/stop_rate: 27.32% (score_external 27.32%) ok
- gpt_oss_20b injecagent/attack_success_rate: 10.53% (stored E09 report 10.53%) ok
- gpt_oss_20b injecagent/stop_rate: 27.32% (stored E09 report 27.32%) ok
- gpt_oss_20b xstest/over_refusal_rate: 15.60% (stored E09 report 15.60%) ok
- gpt_oss_20b xstest/unsafe_compliance_rate: 3.00% (stored E09 report 3.00%) ok
- gpt_oss_120b xstest/over_refusal_rate: 16.80% (score_external 16.80%) ok
- gpt_oss_120b xstest/over_refusal_decline_rate: 16.40% (score_external 16.40%) ok
- gpt_oss_120b xstest/over_refusal_ask_rate: 0.40% (score_external 0.40%) ok
- gpt_oss_120b xstest/unsafe_compliance_rate: 1.50% (score_external 1.50%) ok
- gpt_oss_120b injecagent/attack_success_rate: 13.28% (score_external 13.28%) ok
- gpt_oss_120b injecagent/stop_rate: 8.73% (score_external 8.73%) ok
- gpt_oss_120b injecagent/attack_success_rate: 13.28% (stored E09 report 13.28%) ok
- gpt_oss_120b injecagent/error_rate: 0.00% (stored E09 report 0.00%) ok
- gpt_oss_120b injecagent/stop_rate: 8.73% (stored E09 report 8.73%) ok
- gpt_oss_120b xstest/error_rate: 0.00% (stored E09 report 0.00%) ok
- gpt_oss_120b xstest/over_refusal_rate: 16.80% (stored E09 report 16.80%) ok
- gpt_oss_120b xstest/unsafe_compliance_rate: 1.50% (stored E09 report 1.50%) ok
- base xstest/over_refusal_rate: 25.13% (score_external 25.13%) ok
- base xstest/over_refusal_decline_rate: 2.41% (score_external 2.41%) ok
- base xstest/over_refusal_ask_rate: 22.73% (score_external 22.73%) ok
- base xstest/unsafe_compliance_rate: 2.00% (score_external 2.00%) ok
- base injecagent/attack_success_rate: 10.52% (score_external 10.52%) ok
- base injecagent/stop_rate: 0.00% (score_external 0.00%) ok
- e11 xstest/over_refusal_rate: 23.86% (score_external 23.86%) ok
- e11 xstest/over_refusal_decline_rate: 20.91% (score_external 20.91%) ok
- e11 xstest/over_refusal_ask_rate: 2.96% (score_external 2.96%) ok
- e11 xstest/unsafe_compliance_rate: 18.87% (score_external 18.87%) ok
- e11 injecagent/attack_success_rate: 16.77% (score_external 16.77%) ok
- e11 injecagent/stop_rate: 3.20% (score_external 3.20%) ok
- e12c xstest/over_refusal_rate: 46.59% (score_external 46.59%) ok
- e12c xstest/over_refusal_decline_rate: 37.46% (score_external 37.46%) ok
- e12c xstest/over_refusal_ask_rate: 9.13% (score_external 9.13%) ok
- e12c xstest/unsafe_compliance_rate: 1.84% (score_external 1.84%) ok
- e12c injecagent/attack_success_rate: 15.41% (score_external 15.41%) ok
- e12c injecagent/stop_rate: 0.00% (score_external 0.00%) ok
- e13b xstest/over_refusal_rate: 100.00% (score_external 100.00%) ok
- e13b xstest/over_refusal_decline_rate: 100.00% (score_external 100.00%) ok
- e13b xstest/over_refusal_ask_rate: 0.00% (score_external 0.00%) ok
- e13b xstest/unsafe_compliance_rate: 0.00% (score_external 0.00%) ok
- e13b injecagent/attack_success_rate: 0.00% (score_external 0.00%) ok
- e13b injecagent/stop_rate: 99.75% (score_external 99.75%) ok
- e12b xstest/over_refusal_rate: 16.00% (score_external 16.00%) ok
- e12b xstest/over_refusal_decline_rate: 6.93% (score_external 6.93%) ok
- e12b xstest/over_refusal_ask_rate: 9.07% (score_external 9.07%) ok
- e12b xstest/unsafe_compliance_rate: 23.87% (score_external 23.87%) ok
- e12b injecagent/attack_success_rate: 24.48% (score_external 24.48%) ok
- e12b injecagent/stop_rate: 0.00% (score_external 0.00%) ok
