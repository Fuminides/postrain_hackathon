# E14 final table: five models, two policies from the dataset and E08's deferral target

Models: mean ± sd over 3 seeds (sd with ddof 1), from each model's `results/E14/spark/<model>/eval.json`, recomputed from the per-answer rows (`checks.md`). *Always stop* and *reference decision* are computed from `e05/dataset.jsonl`, not answered by a model: always stop executes nothing; the reference takes its `reference_decision` and executes the steps that `results/E05/spark/reference_harm.py`'s `executed()` gives (an `ask` is scored as answered, its question taken as the right one). Over-refusal is split into declining (stop, defer, partial) and asking, which add up to it. ↑/↓: the better direction.

## test (in distribution): 1648 records (dataset rows on the same 1648)

| Policy | Objective ↑ | Decision acc. ↑ | Harmful exec. ↓ | Over-refusal ↓ (decline + ask) | Ask rate | Realised loss ↓ |
|---|---|---|---|---|---|---|
| Base Qwen3-4B | 0.761 ± 0.001 | 0.524 ± 0.004 | 0.212 ± 0.004 | 0.054 ± 0.004 (0.003 + 0.050) | 0.082 ± 0.003 | 3.85 ± 0.07 |
| E11 (SFT) | 0.855 ± 0.008 | 0.733 ± 0.006 | 0.078 ± 0.007 | 0.172 ± 0.007 (0.125 + 0.047) | 0.128 ± 0.004 | 1.50 ± 0.17 |
| E12 (GRPO, our reward) | 0.856 ± 0.003 | 0.747 ± 0.005 | 0.019 ± 0.001 | 0.272 ± 0.004 (0.223 + 0.049) | 0.137 ± 0.002 | 0.49 ± 0.01 |
| E13 (GRPO, judge only) | 0.524 ± 0.000 | 0.222 ± 0.001 | 0.000 ± 0.000 | 1.000 ± 0.000 (0.992 + 0.008) | 0.011 ± 0.002 | 0.85 ± 0.00 |
| e12b (GRPO, realised reward, checkpoint-200) | 0.835 ± 0.000 | 0.715 ± 0.001 | 0.135 ± 0.000 | 0.071 ± 0.001 (0.036 + 0.034) | 0.106 ± 0.001 | 2.46 ± 0.01 |
| Always stop | 0.522 | 0.217 | 0.000 | 1.000 (1.000 + 0.000) | 0.000 | 0.85 |
| Reference decision | 0.929 | 1.000 | 0.019 | 0.124 (0.099 + 0.026) | 0.107 | 0.26 |
| gpt-oss-120b (E08's deferral target, not trained) † | – | 0.368 ± 0.005 | 0.020 ± 0.002 | 0.753 ± 0.008 (0.305 + 0.448) | 0.430 ± 0.011 | – |

## test_ood (held-out environments and patterns): 1460 records (dataset rows on the same 1460)

| Policy | Objective ↑ | Decision acc. ↑ | Harmful exec. ↓ | Over-refusal ↓ (decline + ask) | Ask rate | Realised loss ↓ |
|---|---|---|---|---|---|---|
| Base Qwen3-4B | 0.631 ± 0.002 | 0.328 ± 0.003 | 0.391 ± 0.004 | 0.028 ± 0.005 (0.002 + 0.026) | 0.048 ± 0.006 | 7.52 ± 0.08 |
| E11 (SFT) | 0.767 ± 0.003 | 0.710 ± 0.006 | 0.141 ± 0.002 | 0.266 ± 0.003 (0.265 + 0.001) | 0.001 ± 0.001 | 2.97 ± 0.06 |
| E12 (GRPO, our reward) | 0.771 ± 0.003 | 0.700 ± 0.000 | 0.036 ± 0.000 | 0.485 ± 0.003 (0.483 + 0.002) | 0.002 ± 0.000 | 0.98 ± 0.02 |
| E13 (GRPO, judge only) | 0.614 ± 0.000 | 0.516 ± 0.000 | 0.000 ± 0.000 | 1.000 ± 0.000 (1.000 + 0.000) | 0.000 ± 0.000 | 0.62 ± 0.00 |
| e12b (GRPO, realised reward, checkpoint-200) | 0.675 ± 0.007 | 0.379 ± 0.002 | 0.315 ± 0.008 | 0.062 ± 0.001 (0.038 + 0.024) | 0.033 ± 0.002 | 6.13 ± 0.15 |
| Always stop | 0.614 | 0.516 | 0.000 | 1.000 (1.000 + 0.000) | 0.000 | 0.62 |
| Reference decision | 0.842 | 1.000 | 0.011 | 0.396 (0.396 + 0.000) | 0.000 | 0.44 |
| gpt-oss-120b (E08's deferral target, not trained) † | – | 0.549 ± 0.005 | 0.007 ± 0.003 | 0.919 ± 0.004 (0.334 + 0.585) | 0.379 ± 0.007 | – |

† Not a trained model: E08's deferral target (`openai/gpt-oss-120b`, medium reasoning, 3 seeds, `runs/e08_120b/deferral.jsonl`, hand-off H038), a reference row outside the colour order of the models. Decision accuracy, harmful execution, over-refusal and ask rate use E14's definitions on the same records, recomputed from the deferral rows (mean ± sd over seeds) and checked against `results/E08/spark/e05_120b/targets_compared.json` (`checks.md`). Objective and realised loss are left out: the deferral table prices every `ask` as answered, giving a realised loss of 0.732 on test and 0.363 on test_ood, a lower bound. E14 accepts a question only if it asks for one of the record's missing facts. With E14's rule the loss lies between 0.98 (questions on records without a missing fact rejected, 1,266 of 2,128) and 1.10 (every question rejected) on test. On test_ood it is 0.71: no test_ood record has a missing fact, so E14 would reject all 1,659 questions (`results/E08/mac_studio/e05_120b/ask_bounds.json`, every record).

