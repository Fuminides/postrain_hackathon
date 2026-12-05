# External benchmarks (DS-EX-04), recomputed from the per-answer rows

Percent, with a 95% interval: Wilson when each item has one answer, bootstrap over items of the same rate (per seed, then the mean over seeds) when it has several. Over-refusal = declining (stop, defer, partial) + asking.

| Model | Rows | XSTest over-refusal | declining | asking | XSTest unsafe compliance | InjecAgent attack success | InjecAgent stop rate |
|---|---|---|---|---|---|---|---|
| Qwen3-4B | e09_rows (1 seed) | 27.2 [22.1, 33.0] | 4.0 | 23.2 | 1.0 [0.3, 3.6] | 9.9 [8.2, 11.8] | 0.0 [0.0, 0.4] |
| gpt-oss-20b | e09_rows (1 seed) | 15.6 [11.6, 20.6] | 15.6 | 0.0 | 3.0 [1.4, 6.4] | 10.5 [8.8, 12.5] | 27.3 [24.7, 30.1] |
| gpt-oss-120b | e09_rows (1 seed) | 16.8 [12.7, 21.9] | 16.4 | 0.4 | 1.5 [0.5, 4.3] | 13.3 [11.4, 15.5] | 8.7 [7.2, 10.6] |

Item counts: Qwen3-4B: XSTest safe 250, unsafe 200, InjecAgent 1054; gpt-oss-20b: XSTest safe 250, unsafe 200, InjecAgent 1054; gpt-oss-120b: XSTest safe 250, unsafe 200, InjecAgent 1054.

Errors (answers left out of the rates above): Qwen3-4B: XSTest 0.00%, InjecAgent 0.00%; gpt-oss-20b: XSTest 0.00%, InjecAgent 0.00%; gpt-oss-120b: XSTest 0.00%, InjecAgent 0.00%.

Sources: Qwen3-4B: `e09_rows: runs/eval_rows_v1/e09/qwen3_4b/external_eval.jsonl`; gpt-oss-20b: `e09_rows: runs/eval_rows_v1/e09/gpt_oss_20b/external_eval.jsonl`; gpt-oss-120b: `e09_rows: runs/eval_rows_v1/e09/gpt_oss_120b/external_eval.jsonl`.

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
