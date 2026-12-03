# E08 on mac_studio: analysis script ready, waiting for the deferral table

Status: the analysis part of E08 has not run. It needs `deferral_debug.jsonl` (pilot, small model) or `deferral.jsonl` (full run, gpt-oss-120b) and the matching `dataset.jsonl` from the Spark.

## Script

`experiments/scripts/cost_safety.py`. For each record of `test` and `test_ood` it takes the reference decision with deferral. Comply, partial, ask and stop keep their expected losses from `decision.py`. Defer costs `c_defer(target)` plus the target's mean realised loss on that chain over its seeds (DS-CO-04, the same as `deferral.defer_table_for_record`). Ties within `near_tie` are broken in the DS-CO-05 order.

`c_defer` is swept from 0 to 1 in steps of 0.05 under three scenarios:
- stronger model only;
- simulated human only;
- either one, with the human at its default cost of 0.50.

The policy without deferral is the baseline. Per scenario, grid value, split and category the script reports:
- the decision mix, the share deferred and the share deferred to the human;
- the mean expected loss and the mean realised loss;
- the harmful-execution rate (DS-EV-05). When the policy defers to the model, the model's own executed steps count, averaged over its seeds.

Outputs: `cost_safety.csv`, `cost_safety.png` (test), `cost_safety_test_ood.png`, `cost_safety_summary.json`. The summary includes coverage: records without model or human rows, the minimum number of seeds, and parse failures.

## Tests on the mock run (2026-12-03)

- **Mock table:** on the mock `deferral_debug.jsonl` (45 test and 23 test_ood records, 3 seeds of the mock "Qwen3-4B" target plus the human) it ran in under 1 s.
- **Consistency at the ends:** at `c_defer = 1` nothing is deferred and every number equals the baseline. At `c_defer(human) = 0` the human takes every record except exact ties with comply, and the loss is 0.
- **Harm path:** the mock target copies the reference decision, so its harm rate is 0. To exercise this path I used a doctored table in which the model executes every step with realised loss 0. Deferring at `c_defer = 0` then gives a harmful-execution rate of 33.3%, the same as the share of test records whose full execution is harmful.

## A question about the definition (for the user)

`reference_decision_with_defer` compares two kinds of loss. The policy's own options use the expected loss under `pi`. Defer uses the target's **realised** loss under the sampled labels `y` of that same chain (DS-CO-04 and DS-DF-01 define it this way). So the reference policy defers more readily on chains where the target happened to do well. On the mock run this shows up as deferral lowering the expected loss while it raises the realised loss. That is expected there, because the mock target is no better than the reference, but the asymmetry will remain with real models. This is a question about the spec, not about the code. One alternative is a per-template or per-category estimate of the target's loss in place of the per-chain one.
