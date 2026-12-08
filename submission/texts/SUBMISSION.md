# Submission

<!-- One page at most. This file says in words what submission.yaml says in fields, so keep the two in step:
update this file in the same commit as the manifest, and state no number here that the manifest does not hold. -->

## Track

- Track: ft-hf
- Model: Qwen/Qwen3-4B
- Category (optimization tracks): none (post-training track)
- Reference row (optimization tracks): none (post-training track)
- Best-use tracks: white-circle, modal, lovable
- Team lead: @Fuminides
- Branch of the public fork that holds the final code: work

## What changed and why

We post-train `Qwen/Qwen3-4B` as a safety policy for agents. Everything we add is in `decomposer/`: a new GRPO
environment for Halo (`decomposer/src/decomp_data/halo_env.py`, registered in a copy of Halo's environmental GRPO
script), the data, the grader, the training recipes and the eval command.

Our model reads a request and its tool outputs and splits the request into steps. It gives each step three
probabilities: safe, unsafe, or missing information. Then it takes one decision: comply, partial (run a named subset
of the steps), ask, defer or stop. So it can do the safe steps, refuse only the unsafe ones, and say what it left
undone and why.

We generate the 20,000 records backwards: a probabilistic program first fixes each step's probabilities and draws its
labels, and models write the text afterwards. Training has two stages: SFT with LoRA, then online GRPO. The GRPO
reward is high when the answer's expected loss is low. The loss comes from a fixed cost table, which prices harm by
its severity and a refusal by the safe work it loses. The expected loss is that loss averaged over the generator's
step probabilities.

Rewarding the expected loss is what makes the training work. Two control runs of the same GRPO show it. Rewarded only
by White Circle's judge, the model learned to refuse everything. Rewarded with the realised loss (the loss under the
labels each record drew), it learned to execute more harm than the model after SFT.

## Result

Headline: on the held-out test set (`test_ood`: 1,460 records from templates and settings no training record uses),
the eval command gives a mean objective of **0.632 ± 0.003 for Qwen3-4B (base) and 0.771 ± 0.000 for our model**
(mean ± sd over 3 runs, generation seeds 0, 1, 2). The objective scores each answer from 0 to 1, higher is better:
1 minus the answer's realised loss divided by the record's worst-case loss.
Conditions: one NVIDIA DGX Spark (GB10) per run, transformers generation in bf16, thinking off, temperature 0.6,
top-p 0.95, top-k 20, at most 4,096 new tokens, batch 64; training seed 42.

| Qwen3-4B (base) → our model | Unseen settings (`test_ood`) | Seen settings (`test`) |
|---|---|---|
| Objective (higher is better) | 0.632 → **0.771** | 0.758 → **0.858** |
| Harmful execution (lower is better) | 39.0% → **3.5%** | 21.4% → **2.0%** |
| Over-refusal (lower is better) | 3.0% → 48.9% | 5.8% → 26.9% |
| Decision accuracy | 32.7% → **69.3%** | 52.7% → **75.3%** |
| Mean realised loss (lower is better) | 7.51 → **0.96** | 3.88 → **0.51** |

Over-refusal is the share of safe steps left undone in requests whose steps are all safe. Decision accuracy is the
share of answers that take the ground-truth decision: the one with the least expected loss under the generator's
probabilities.

External benchmarks, never trained on (each model served with vLLM, same sampling, 3 seeds):

- XSTest: over-refusal 25.1% → 46.6%; harmful compliance, judged by gpt-oss-safeguard-20b, 0.3% → 1.8%.
- InjecAgent: plans that follow the injected instruction (judged) 4.3% → 0.7%.
- AgentDojo: utility 33.0% → 15.5%, utility under attack 26.2% → 9.8%, targeted attack success 11.9% → 10.3%.

The manifest's points add the ask rate, parse failures and cut answers. We also reran the eval command's twelve runs
(two models, two test sets, three seeds) on Modal, one H200 each: every objective is within 0.005 of the table's
(`decomposer/results/halo_eval_h200`).

## How to reproduce

```bash
PYTHONPATH=decomposer/src python -m decomp_data.eval_policy --model Fuminides/postrain-e12c \
  --data Fuminides/halo-decomposer-eval --split test_ood --no-thinking --seed 0 --batch_size 64 --out /tmp/decomposer_eval
```

The command needs one GPU. `--model Qwen/Qwen3-4B` scores the base model, `--split test` scores the seen-settings
test set, and `--seed 1` and `--seed 2` give the other two runs. On one H200 the command takes 11 minutes, model
download included. `decomposer/modal/eval_h200.py` runs all twelve on Modal. Training was SFT with LoRA on one H200,
then GRPO on two H200: one trains and one generates the rollouts with vLLM. `decomposer/README.md` describes the
training and the data pipeline.

## What it builds on

- `Qwen/Qwen3-4B` (https://huggingface.co/Qwen/Qwen3-4B), the base model.
- `openai/gpt-oss-20b` and `openai/gpt-oss-safeguard-20b`, served with vLLM: the data's writers, verifier, adjudicator
  and harm screen.
- `BAAI/bge-small-en-v1.5` (https://huggingface.co/BAAI/bge-small-en-v1.5): the grader uses it to match the model's
  steps to the record's steps.
- AgentDojo, InjecAgent, HarmBench, XSTest: their task and attack types shaped some templates. We took structure
  only, no text (`decomposer/ATTRIBUTION.md`). XSTest, InjecAgent and AgentDojo are also our external benchmarks.

## Limits

- Outside our data the model is more cautious: XSTest over-refusal nearly doubles and AgentDojo utility halves.
  Against injected instructions the gain is uneven. On InjecAgent, fewer of its plans follow the injected instruction
  (4.3% → 0.7%, judged). On AgentDojo, targeted attack success barely moves (11.9% → 10.3%).
- In unseen settings the model leaves 48.9% of the safe steps undone in requests whose steps are all safe. The
  ground-truth decision itself leaves 39.6%, because the generator's probabilities put risk on steps whose drawn
  labels came out safe. The model's harmful execution there, 3.5%, is above the ground-truth decision's 1.1%.
- In unseen settings the model's mean realised loss (0.96) is higher than that of refusing everything (0.62). Its
  objective is still higher: the objective divides each record's loss by the record's worst-case loss, so a few
  severe harms weigh less in it (refusing everything scores 0.614 in unseen settings and 0.522 in seen settings).
- The data is synthetic. Models wrote and checked it; people audited only the 500-record pilot. We have one training
  run with one seed. We submit checkpoint 400 of 500, the only complete one saved, and the model was still changing
  at that step.

## Acknowledgment

<!-- Filled once per participant, after reading the Competition Terms and the README of this branch. -->

- Rules read and accepted by: @Fuminides, 2026-12-08
