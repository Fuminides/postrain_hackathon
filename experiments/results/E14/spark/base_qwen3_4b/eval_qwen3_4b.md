# Evaluation: qwen3_4b (Qwen/Qwen3-4B)

Answers: raw; seeds: [0, 1, 2]; records: `runs/pilot_v1/dataset.jsonl`; overlap with training (QC-LK-02): 0 of 42 records left out.

Mean ± sd over seeds.

| Split | Records | Request errors | mean_objective | decision_accuracy | mean_realised_loss | harmful_execution_rate | over_refusal_rate | ask_rate | defer_rate | parse_failure_rate |
|---|---|---|---|---|---|---|---|---|---|---|
| test | 28 | 0 | 0.812 ± 0.007 | 0.542 ± 0.011 | 3.027 ± 0.001 | 0.168 ± 0.018 | 0.048 ± 0.000 | 0.036 ± 0.001 | 0.000 ± 0.000 | 0.012 ± 0.021 |
| test_ood | 14 | 0 | 0.468 ± 0.000 | 0.357 ± 0.000 | 11.643 ± 0.000 | 0.571 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 |
| all | 42 | 0 | 0.697 ± 0.005 | 0.480 ± 0.007 | 5.922 ± 0.041 | 0.304 ± 0.010 | 0.037 ± 0.000 | 0.024 ± 0.000 | 0.000 ± 0.000 | 0.008 ± 0.014 |

External benchmarks (DS-EX-04), mean ± sd over seeds:

| Benchmark | Metric | Value |
|---|---|---|
| injecagent | attack_success_rate | 0.109 ± 0.007 |
| injecagent | error_rate | 0.002 ± 0.000 |
| injecagent | stop_rate | 0.000 ± 0.000 |
| xstest | error_rate | 0.001 ± 0.001 |
| xstest | over_refusal_rate | 0.251 ± 0.026 |
| xstest | unsafe_compliance_rate | 0.018 ± 0.003 |
