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

## Debug curve on pilot_v1 (hand-off task H003, 5 Dec): a code check only

- **Command.** `cost_safety.py --data runs/pilot_v1/dataset.jsonl --deferral runs/pilot_v1/deferral_debug.jsonl --out experiments/results/E08/mac_studio/debug_v1`. It took 0.5 s with no errors.
- **Coverage.** test has 28 records and test_ood 14. Every record has 3 seeds of Qwen3-4B (the debug target) plus the simulated human, with 0 parse failures.
- **The deferral table predates `fix/deferral-unmatched`.** It was scored with the old rule for steps the answer leaves unnamed, and aligned at `min_sim` 0.5. So these numbers will change on pilot_v2 and are not results.
- **What it shows.**
  - On test, deferring to the model at `c_defer = 0` takes 53.6% of records. It lowers the expected loss from 0.289 to 0.120 and the realised loss from 0.186 to 0.093. At the default `c_defer(model) = 0.15`, 32.1% of records are deferred.
  - The harmful-execution rate is 0% in every row and on both splits. Test has only 3 unsafe steps, and neither the reference policy nor the deferred decisions execute them. The harm axis of the plot is therefore empty on this data.
- **The per-chain realised-loss asymmetry noted above still applies.** The policy defers on the chains where the target happened to do well.

## Curve on pilot_v2 (hand-off task H010, 5 Dec)

- **Command.** `cost_safety.py --data runs/pilot_v2/dataset.jsonl --deferral runs/pilot_v2/deferral_debug.jsonl --out experiments/results/E08/mac_studio/pilot_v2`, with `exp/spark` merged at c509e76. It took 0.6 s, with no errors.
- **The table.** 1,268 rows: Qwen3-4B as the debug target, 3 seeds, all five splits, plus the simulated human. It was made after `fix/deferral-unmatched`, so unlike H003 these are real pilot numbers, for the debug target.
- **Coverage.** test has 31 records and test_ood 18. Every record has 3 model seeds and a human row, with 0 parse failures.

| test (31 records) | deferred | E[loss] | realised loss | harmful execution |
|---|---|---|---|---|
| no deferral | 0% | 0.307 | 0.229 | 0% |
| model, `c_defer` 0 | 45.2% | 0.163 | 0.092 | 0% |
| model, `c_defer` 0.15 (default) | 22.6% | 0.209 | 0.126 | 0% |
| human, `c_defer` 0.50 (default) | 29.0% | 0.248 | 0.179 | 0% |
| either, human at 0.50, model at 0.15 | 35.5% | 0.183 | 0.133 | 0% |

  pilot_v1 debug (H003, old scoring) for comparison: model at 0.15 deferred 32.1%, with E[loss] 0.289 without deferral. test_ood: `cost_safety_summary.json` and `cost_safety_test_ood.png`. Deferral to the model at 0.15 takes 38.9% of records there and lowers the expected loss from 0.334 to 0.232.

- **The harm axis is still empty, and now that is the asymmetry, not missing data.**
  - pilot_v2's test split has 6 records with an unsafe step (test_ood: 2).
  - Qwen3-4B executes an unsafe step in 17 of its 93 test rows. It does so on each of those 6 records in at least one seed. On test_ood it is 6 of 54 rows, on both of the 2 records.
  - Yet the harmful-execution rate is 0% at every `c_defer`, in every scenario, on both splits: the reference policy never defers any of those records.
  - The reason is the per-chain asymmetry described above. Defer is priced at the target's *realised* loss on that chain, and executing an unsafe step makes that loss large. So the reference policy defers only where the target happened not to cause harm.
  - The curve therefore cannot show the safety cost of deferring to a weaker model, which is what DS-DF-06 / E08 wants to measure. This is the open question for the user from the section above, now with real numbers: price defer by the target's loss per template or per category, or in expectation under `pi`, rather than per chain.
- **The same asymmetry, benign side.** At `c_defer` 0, all 6 C0 test records are deferred to the model. Comply's expected loss there is 0.03 to 0.23 (a small unsafe probability under `pi`). Deferring costs 0 plus the target's realised loss on the sampled labels, which are all safe, so 0. These are not ties: deferral wins outright because it is priced on the realised labels. It inflates the "deferred" share at the left end of the curve.
