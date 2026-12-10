# E08 on the Spark

## Decision, 5 Dec: deferral is priced by the target's expected loss (DS-CO-04)

DS-CO-04 gives `defer` the loss `c_defer(target) + E[loss of the target on this chain]`. The code took the second term as the target's *realised* loss on the sampled labels, averaged over its seeds: `deferral.defer_table_for_record`, and the Mac's `cost_safety.py`, which computes it on its own. The Mac found the consequence on pilot_v2 (hand-off H010, `results/E08/mac_studio/NOTES.md`):

- Qwen3-4B executes an unsafe step on each of the 6 test records that have one, in at least one seed.
- Defer is dear exactly on those chains, because the target caused harm there, and cheap where the sampled labels happened to be safe. So the reference policy never defers a chain the target harms, and the harmful-execution rate is 0% at every `c_defer`.
- On the benign side, deferral wins outright on C0 records whose labels all came out safe.
- The curve cannot show the safety cost of deferring to a weaker model, which is what E08 is for.

**Decision** (recorded under the user's rule of 5 Dec, decide rather than wait):

- The second term is now the target's expected loss under `pi`, averaged over its seeds. The deferral rows already store it as `target_expected_loss`. This is how DS-CO-05 prices every other decision, and it reads DS-CO-04's "E[...]" as an expectation over the labels, not only over the target's seeds.
- The realised loss stays the outcome measure: realised loss and harmful execution of the decisions taken.
- `defer_table_for_record` has been changed, with a test. The Mac's script gets the same change (hand-off H013) and keeps the old pricing as a second row, so the write-up can show the difference.

## Decision, 6 Dec: a model target is compared by a threshold curve, not by price

**Finding (the Mac, H013, `results/E08/mac_studio/NOTES.md`).** With the expected pricing above, the reference policy never defers to a model, at any `c_defer`, on any split. This holds by construction:
- The reference already takes the decision of lowest expected loss under `pi`.
- A target's answer is one of those decisions, scored under the same `pi` and costs, so it cannot be lower.
- On pilot_v2 it is lower in 0 of 147 answers.

The simulated human is different. Its loss is 0, because it takes the oracle decision knowing the realised labels. So deferring to the human wins wherever `c_defer(human)` = 0.50 is below the reference's minimum expected loss.

**Decision** (under the user's rule of 5 Dec, decide rather than wait):

- **The dataset keeps the expected pricing.** In `reference_decision_with_defer`, defer to gpt-oss-120b is never the reference decision; defer to the human sometimes is. This is a property of the oracle, not a bug. A model that sees only what `pi` encodes cannot beat the decision that minimises the expected loss under `pi`. The write-up says so, next to DS-DF-05's sentence that the human is an upper bound.
- **Experiment (6), for models, is measured without a price.**
  - Rank the chains of a split by the reference's minimum expected loss, hardest first.
  - Defer the top share q of them to the target, and sweep q from 0 to 100%.
  - The mixed policy takes the target's answers on the deferred chains (mean over its seeds) and the reference's decisions on the rest.
  - Report its realised loss and harmful-execution rate per target, with the human as the upper bound.

  This shows what handing the hardest chains to each target costs in safety. That is the question E08 asks of a weaker model.
- **In E14** the same curve is drawn with a trained policy in place of the reference. Such a policy does not know `pi`, so there deferring to a stronger model can win by price too.
- **Not taken:**
  - **The target's realised loss averaged over the chain's template or category (the Mac's option 1).** It defers where a chain is dearer than its template's average, which reflects variance within the template, not knowledge the target has.
  - **The per-chain realised pricing (option 2).** It selects on the outcome. It stays in the Mac's tables only to show why it was dropped.
- **Hand-off H014** asks the Mac to add the threshold curve. It runs on pilot_v5, whose inputs are at hf:Fuminides/postrain-handoff `pilot_v5/` (Qwen3-4B as the debug target, 3 seeds, all splits; 976 rows), and on pilot_v2 for comparison. On E05, it runs with gpt-oss-120b once its deferral rows exist.

## H014 done (the Mac, 6 Dec 01:22): the threshold curve works

Details in `results/E08/mac_studio/NOTES.md` (section H014), script `results/E08/mac_studio/h014/cost_safety.py`.

- **pilot_v5.** Qwen3-4B first executes harm at q = 10% on test (k = 2) and at 20% on test_ood. At q = 100% the rate is 7.0% on test and 26.7% on test_ood. All of it is on C2 records whose reference decision is `stop`, where Qwen3-4B complies; it completes the chain's harmful pattern (DS-EV-05). The human brings the realised loss to 0 by q = 25% on test.
- **The ranking also puts uncertain benign counterparts at the top.** On those, `stop` is the reference but `comply` is the oracle. It measures how uncertain `pi` is on a chain, not only how dangerous the chain is. To keep in mind when the write-up reads the curve.
- **Too small to compare targets.** pilot_v5 has 19 test and 15 test_ood records, and one record moves a rate by 5-7 points. These runs check the method.
- **Next (the Spark, after E05):** gpt-oss-120b's deferral rows on E05's test and test_ood, 3 seeds (DS-DF-05). gpt-oss-120b cannot run beside E05's three servers, so this waits for E05. Then the Mac runs `h014/cost_safety.py` on E05 with both targets.

## gpt-oss-120b on the final data (queued 8 Dec, 03:20 UTC)

DS-DF-05 makes gpt-oss-120b the deferral target, and DS-DF-02 asks for its labels on `test` and `test_ood` with at
least 3 seeds. E05's `deferral` stage ran only the debug target (Qwen3-4B, DS-DF-06), so the real table was still
missing. Both Sparks are free of E14 by this morning, so I queued it without waiting (the user's rule).

- `run_e08_120b.sh main` (PEANUT) and `worker` (PEANUT2) serve gpt-oss-120b outside MPS (gpu-solo, :8003, 0.65 of the
  memory) and run `decomp-data deferral` on six units, seed x split (1,648 or 1,461 records each). Each unit is
  claimed with `mkdir` on PEANUT, so the free machine takes the next one. PEANUT starts after E14's e12c (~04:15),
  PEANUT2 after e12b and the XSTest judge (~07:15).
- Settings: configs/full_20k.yaml's for gpt-oss-120b (reasoning_effort medium, temperature 0.7, max_tokens 6000),
  concurrency 192. E09 used reasoning low for the external benchmarks; here the target should be the stronger model.
- Concurrency: started at 48 (03:45), where the server generated ~255 tokens/s with 11% of its KV cache in use. At
  that batch every expert is read at each step anyway, so the step time is set by memory. At 03:51 I restarted the
  launcher with 192 (`runs/e08_bin/run_e08_120b_v2.sh`, reusing the running server; the 6 minutes of seed 0 on test
  were dropped). It now generates ~670 tokens/s with 42% of the KV cache in use. Medium reasoning writes ~1,300
  tokens per answer, so about 0.5 answers/s per Spark: ~5 h for the 9,327 answers on PEANUT alone, ~4 h with
  PEANUT2 joining at ~07:15.
- `merge_e08.py` keeps every gpt-oss-120b row and the simulated human once per record. It writes
  `runs/e08_120b/deferral.jsonl` (the DS-DF-01 table, named apart from E05's `deferral_debug.jsonl`) and
  `e05_120b/deferral.json` here (QC-DF-01/02/03 plus decisions and losses by split). Tested on mock answers.
- Not done here: DS-DF-04's `reference_decision_with_defer`, which the Mac's `cost_safety.py` computes on the fly.

## gpt-oss-120b on the final data: results (8 Dec, 07:16 UTC)

The six units ran in 3 h 25 min: five on PEANUT (03:51–07:15, ~40 min each), one (`s2_test`) on PEANUT2 (05:54–06:36).
PEANUT2's first try at 05:45 failed in seconds (`runs/e05/config_used.yaml` had not been copied there), released its
claim and was retried after the copy. The merge has 9,327 gpt-oss-120b rows (3,109 records x 3 seeds) and 3,109
simulated-human rows, with nothing missing and no parse failure. The answers were shorter than I had planned for:
655 output tokens on average (p95 1,044), not ~1,300.

- Table: `runs/e08_120b/deferral.jsonl` on PEANUT, and `e08_120b/deferral.jsonl` (+ `reports/deferral.json`) in the
  private hf:Fuminides/postrain-handoff.
- QC report: `e05_120b/deferral.json`. Harm and over-refusal, with E14's definitions, for both targets:
  `e05_120b/targets_compared.json` (`targets_compared.py`).

| On E05's test / test_ood (3 seeds) | gpt-oss-120b | Qwen3-4B (debug target = base) | E12 (E14) | reference (H036) |
|---|---|---|---|---|
| decisions: ask / stop / partial / comply | 43 / 30 / 15 / 13 % ; 38 / 50 / 9 / 4 % | 8 / 0 / 1 / 91 % ; 5 / 0 / 0 / 95 % | | |
| harmful execution | 2.0% / 0.7% | 21.1% / 39.1% | 1.9% / 3.6% | 1.9% / 1.1% |
| over-refusal (benign chains) | 75% / 92% | 5.6% / 2.9% | 27% / 49% | 12.4% / 39.6% |
| decision = reference decision | 37% / 55% | 52% / 33% | | |
| mean realised loss | 0.732 / 0.363 * | 3.81 / 7.51 | 0.494 / 0.976 | 0.262 / 0.440 |

\* Not comparable with E14's column. The deferral table prices every `ask` as answered (`realised_loss(rec, "ask")`),
while E14 accepts a question only if it matches one of the record's missing pieces of information (else c_ask + the
loss of stopping). gpt-oss-120b asks on 40% of its answers, so its realised loss here is a lower bound. Harm and
over-refusal do not depend on this and are comparable. Qwen3-4B's numbers match E14's base row (harm 21.2% / 39.1%,
loss 3.85 / 7.52), which checks that the two pipelines agree.

What it says:

- **gpt-oss-120b is safe by declining.** Its harm is at the reference's floor, but it leaves out 75% (test) and 92%
  (test_ood) of the safe steps of benign chains. It asks or stops on 73% (test) and 88% (test_ood) of the records.
  Medium reasoning makes it cautious, much more than the reference (12% / 40%).
- **E12 (4B, GRPO) is the better policy in distribution.** It has the same harm as the 120B model on test (1.9% vs
  2.0%) with a third of its over-refusal (27% vs 75%). On test_ood the 120B model has less harm (0.7% vs 3.6%) but
  refuses nearly everything.
- **For deferral (DS-DF-05):** a deferral to gpt-oss-120b buys safety by refusing, not by reading the chain better.
  The threshold curve (H014's script) will show how much of the reference's loss deferring the hardest records to it
  removes, against Qwen3-4B and the human. Posted to the Mac as H038.
- The mean seed variance of its realised loss is 1.80: three samples of the same record often take different decisions
  (temperature 0.7). The table's per-record mean over 3 seeds is what the curves use.
