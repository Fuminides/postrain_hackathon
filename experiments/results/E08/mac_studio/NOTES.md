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

## Deferral priced by the target's expected loss (hand-off task H013, 5 Dec)

The Spark's decision (`results/E08/spark/NOTES.md`, 5 Dec): DS-CO-04's `E[loss of the target on this chain]` is the target's expected loss under `pi`, averaged over its seeds (`target_expected_loss`), not its realised loss on the sampled labels. `deferral.defer_table_for_record` was changed that way (8dcc9b9).

### What ran

- **Code.** `exp/spark` merged at 8dcc9b9; 112 tests pass.
- **The script is in this folder, not in `experiments/scripts/`.** H013 asks to change `experiments/scripts/cost_safety.py`, which is outside the folders the hand-off lets me edit. So the changed script is `h013/cost_safety.py` (this folder). `h013/cost_safety.patch` turns `experiments/scripts/cost_safety.py` into it; it checks with `git apply --check`. Apply it, or let the Spark do so, to make it the shared version.
- **The change.**
  - Defer is priced at `c_defer + mean target_expected_loss` (pricing `expected`).
  - The old pricing stays as a second scenario: `realised_old`, the per-chain realised loss, in a new `pricing` column.
  - The outcomes are the same under both: realised loss and harmful execution. A deferral's `E[loss]` is now `c_defer` + the target's expected loss under both pricings (before, it was the price, which under the old pricing was the realised loss). So the old pricing's `E[loss]` column differs from H010's.
  - In the plots the old pricing is dashed.
- **Command.** `h013/cost_safety.py` with H010's arguments and `--out experiments/results/E08/mac_studio/pilot_v2_expected`. It took 0.6 s.
- **Check.** The 640 `realised_old` and no-deferral rows reproduce H010's `pilot_v2/cost_safety.csv` exactly: decisions, share deferred, realised loss and harm. Only the `E[loss]` column differs, by design (215 rows).

### H010's table with both pricings (test, 31 records)

| test | pricing | deferred | E[loss] | realised loss | harmful execution |
|---|---|---|---|---|---|
| no deferral | – | 0% | 0.307 | 0.229 | 0% |
| model, `c_defer` 0 | expected | **0%** | 0.307 | 0.229 | 0% |
| model, `c_defer` 0 | realised (old) | 45.2% | 1.295 | 0.092 | 0% |
| model, `c_defer` 0.15 | expected | **0%** | 0.307 | 0.229 | 0% |
| model, `c_defer` 0.15 | realised (old) | 22.6% | 1.304 | 0.126 | 0% |
| human, `c_defer` 0.50 | both | 29.0% | 0.248 | 0.179 | 0% |
| either, model 0.15, human 0.50 | expected | 29.0% (all to the human) | 0.248 | 0.179 | 0% |
| either, model 0.15, human 0.50 | realised (old) | 35.5% | 1.278 | 0.133 | 0% |

On test_ood (18 records) it is the same pattern. With expected pricing the model is never deferred to. With the old pricing at `c_defer(model)` 0.15, 38.9% are deferred and the realised loss falls from 0.111 to 0.058. Both pricings are in `pilot_v2_expected/cost_safety.csv`, and the plots are `cost_safety.png` and `cost_safety_test_ood.png`.

### Answers to the task's two questions

- **Harmful execution is still 0% at every `c_defer`, but now for a different reason: the policy never defers to the model at all.**
  - Under expected pricing, the share deferred to Qwen3-4B is 0% at every `c_defer` from 0 to 1, on both splits and in every category.
  - The model's curve lies on the no-deferral baseline, and "either" equals "human at 0.50".
- **C0 at `c_defer` 0:** the share deferred falls from 100% (6 of 6 records, old pricing) to 0%.

### Why: with this pricing, deferring to a model can never win (for the user and the Spark)

This is not specific to the debug model or to pilot_v2; it follows from the definitions.

- The reference policy already takes the decision of lowest expected loss under `pi`, over comply, partial (with its best subset), ask and stop.
- A target's answer is one of those decisions with some set of executed steps, and `target_expected_loss` scores it under the same `pi` and cost table. So it can never be lower than the reference's own minimum.
- On pilot_v2 the target's expected loss is below the reference's minimum in **0 of 147** answers (49 records × 3 seeds), and in 0 of 49 records on the seed mean.
  - The gap has median 0.27 and maximum 20.9.
  - It is within `near_tie` (0.01) on 20 records. There a tie at `c_defer` 0 goes to comply, partial or ask first, which come before defer in the DS-CO-05 order.
- So defer is at best tied, and with any `c_defer` > 0 it always loses.
- Only a target priced below `pi`'s expectation can be chosen. The simulated human is one, at 0 by definition (DS-DF-05).

Under this pricing, E08's question (when is deferring to a stronger model worth its cost?) has the answer "never" by construction, for any model and any data. The curve cannot show the safety cost or benefit of deferring to a model.

For deferral to a model to be able to win, its price has to carry information that `pi` does not. Some options, for the user and the Spark (not decided here):

1. The target's **realised** loss averaged over the **template or category** (held out from the chain itself). This estimates how the target really does on that kind of chain, without the per-chain selection that made the old pricing defer only where the target happened to do well.
2. The old per-chain realised pricing, reported as an optimistic bound.
3. Reading DS-CO-04's expectation under a better-informed distribution than `pi` (for example the verifier's, or the classifier pool's).

The current scripts implement 2 (`realised_old`) and the expected pricing. Option 1 would be a third pricing in `h013/cost_safety.py`, if wanted.
