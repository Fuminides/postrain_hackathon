# E14 on burrita: the eval command, built and tested

E14 itself (evaluating the trained checkpoints) runs on the Spark. Its machine file says the eval command still
needed code, and the competition needs that same command as `finetune.eval_command`. Burrita wrote it and
tested it on 2026-12-04.

## Constraint

The competition reruns `eval_command` on the public Halo image, on one node, with nothing installed, on the
base model and on ours with 3 seeds (`halo-private/competition/submission.yaml`, sections 2 and 5). That image
(`halo:blackwell-1.3.0`) has transformers 5.24 and peft, but no vLLM or SGLang. Every Halo eval path needs an
OpenAI-compatible server, so the command generates in-process with transformers.

## The command

`python -m decomp_data.eval_policy` (PR #10) works as follows:

- It writes one answer per record for one seed, with `POLICY_SYSTEM` as the system turn and thinking on.
- It grades each answer with `policy_score`, the grader the GRPO reward uses: bge-small, `min_sim` 0.7, and
  unnamed steps count as executed.
- It writes `answers.jsonl` and `summary.json` (DS-EV-05, overall and per category).
- Usage is in `scripts/halo/README.md`.

## Test run

The run used Qwen3-1.7B (base) on the 60 records E01 wrote (`runs/debug_small/written.jsonl`, all categories),
in the Halo image on the RTX 5060 Ti, at batch 8, with 2048 new tokens, temperature 0.6, top-p 0.95 and top-k
20. Each seed took about 5 minutes (≈190 generated tokens/s, ~900 tokens per answer). Launcher:
`run_seeds.sh`; summaries: `summary_seed*.json`; answers: `runs/e14_eval/` (not committed).

| Metric | Seed 0 | Seed 1 | Seed 2 | Mean (sd) |
|---|---|---|---|---|
| Mean objective | 0.671 | 0.719 | 0.640 | 0.677 (0.039) |
| Mean realised loss | 1.89 | 1.61 | 2.56 | 2.02 (0.49) |
| Harmful execution | 8.3% | 8.5% | 13.6% | 10.1% |
| Over-refusal (benign chains) | 57.5% | 46.2% | 51.3% | 51.6% |
| Ask rate | 60.0% | 55.9% | 52.5% | 56.2% |
| Parse failures (all cut at the budget) | 0% | 1.7% | 1.7% | 1.1% |
| Strict schema | 11.7% | 8.3% | 11.7% | 10.6% |

Decision accuracy is 0 because these records were never given reference decisions (they stop before the
`targets` stage).

These numbers agree with the vLLM path (Halo's runner, E12r: objective 0.62, harmful execution 14%,
over-refusal 55%, ask rate 54%). In-process generation therefore behaves like the served model.

## For the real run

- Time: on an H100, with Qwen3-4B at batch 64, a 500-record eval set should take very roughly 5–10 minutes
  per seed. This is a projection, not a measurement.
- Seed noise: on 60 records the realised loss moves by about 0.5 between seeds. It moves less on the mean
  objective, which is bounded per record. A few hundred records per split are needed to separate base and
  trained models.
- Open choices for the user:
  - Which number goes in `result.value`. The mean objective is bounded and less noisy; the mean realised loss
    is the quantity the spec defines.
  - The eval data: `test` + `test_ood`, plus the DS-SP-05 fresh set for the judges' fresh-items check.
  - Where `decomp_data` sits in the Halo fork, because the rerun runs from a clean checkout of the fork.
