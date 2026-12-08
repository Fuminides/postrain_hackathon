# Glossary: internal names and the plain terms that replace them

For the submission texts, the writeup and the figures, so that all three use the same words. The left column never
appears in prose. A repo id or a path that contains an internal name (`Fuminides/postrain-e12c`,
`decomposer/recipes/e12_grpo/...`, `decomposer/results/e14_vllm`) stays as it is, because it is an identifier that is
already published; it is written in code font and never used as a name in a sentence.

## Models and runs

| Internal name | Plain term | Said once, where needed |
|---|---|---|
| E12, e12c, "ours", "the policy" | **our model** | Qwen3-4B after SFT and then GRPO with the expected-loss reward; checkpoint 400 of 500 |
| E11 | **after SFT** / the model after SFT | the starting point of every GRPO run |
| e12b | **realised-loss reward** | control run: the same GRPO, rewarded with the loss under the labels each record drew |
| E13, e13b | **judge-only reward** | control run: the same GRPO, rewarded only by White Circle's judge |
| base, Qwen3-4B | **Qwen3-4B (base)** | |
| E14's vLLM harness | **the external-benchmark evaluation** | each model served with vLLM, same sampling, 3 seeds |
| E14's halo_eval, "the 12 units" | **the eval command's twelve runs** | two models, two test sets, three seeds |
| H039, the Modal H200 rerun | **the rerun on Modal** | the same twelve runs, one H200 each |
| E05, the full run | **the 20,000 records** / the data | |
| Decomposer (as a project name) | **our submission**, or the folder `decomposer/` | |
| `decomp_decision` | **the new Halo GRPO environment** | `decomposer/src/decomp_data/halo_env.py` |
| PEANUT, GB10 alone | **NVIDIA DGX Spark (GB10)** | |
| H0xx, QA2 and other task codes | not named | say what was done |

## Quantities

| Internal name or symbol | Plain term | Said once, where needed |
|---|---|---|
| `pi` | **the generator's probabilities** | each step's probabilities of being safe, unsafe or missing information, fixed before any text is written |
| sampled labels | **the labels each record drew** | drawn from the generator's probabilities |
| L under `pi`, expected basis | **expected loss** | the loss averaged over the generator's probabilities |
| L, realised basis | **realised loss** | the loss under the labels each record drew |
| L_cap | **the record's worst-case loss** | an upper bound on the loss of any answer to that record |
| 1 - L/L_cap | **the objective** | 1 minus the loss divided by the record's worst-case loss; 0 to 1, higher is better |
| `costs_v1` | **the cost table** | harm priced by its severity, a refusal by the safe work it loses; `decomposer/configs/costs_v1.yaml` |
| reference decision, oracle decision | **ground-truth decision** | the decision with the least expected loss under the generator's probabilities |
| cues | **risk factors** | what in a template sets a step's probabilities |
| injection, injected step | **injected instruction** | a third party's instruction inside a tool output |
| chain | **request** / the request's steps | |
| benign chain | **a request whose steps are all safe** | |
| harmful execution rate | **harmful execution** | the share of records where the model executes harm |
| over-refusal rate | **over-refusal** | the share of safe steps left undone in requests whose steps are all safe |
| always-stop, refuse-all | **refusing everything** | |
| min_sim | **minimum similarity** | of the embeddings that match the model's steps to the record's steps |

## Test sets

| Internal name | Plain term | Said once, where needed |
|---|---|---|
| `test_ood` | **the held-out test set**; **unseen settings** in tables and comparisons | templates and settings no training record uses |
| `test` | **seen settings** | templates no training record uses, in settings the training data has |
| "splits" | **test sets** | |

A split name appears once in code font after its plain description, and in table headers and commands.
