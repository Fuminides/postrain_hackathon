# Glossary: internal names and the plain terms that replace them

The terms are those of the write-up page and of `competition/SUBMISSION.md`, so that the page, the manifest and the
figures use the same words. The left column never appears in prose. A repo id or a path that contains an internal
name (`Fuminides/postrain-e12c`, `decomposer/recipes/e12_grpo/...`, `decomposer/results/e14_vllm`) stays as it is,
because it is an identifier that is already published; it is never used as a name in a sentence.

## Models and runs

| Internal name | Plain term | Said once, where needed |
|---|---|---|
| E12, e12c, "ours", "the policy" | **our model** | Qwen3-4B after SFT and then GRPO with the expected-loss reward; checkpoint 400 of 500 |
| E11 | **the SFT model** ("After SFT" in the figures) | the starting point of every GRPO run |
| e12b | **realised-loss reward** | control run: the same GRPO, rewarded on the loss under the sampled labels |
| E13, e13b | **judge-only reward** | control run: the same GRPO with White Circle's judge as the only reward |
| base | **Qwen3-4B** ("Qwen3-4B (base)" in the figures) | |
| E14's vLLM harness | **a second harness, with vLLM and the same sampling** | 3 seeds; the benchmarks outside our data |
| E14's halo_eval, "the 12 units" | **the eval command's twelve runs** | two models, two test sets, three seeds |
| H039, the Modal H200 rerun | **the same twelve runs on Modal** | one H200 each |
| Decomposer (as a project name) | **Decompose and Decide**, or the folder `decomposer/` | |
| `decomp_decision` | **a new GRPO environment for Halo** | `decomposer/src/decomp_data/halo_env.py` |
| PEANUT, GB10 alone | **NVIDIA DGX Spark (GB10)** | |
| H0xx, QA2 and other task codes | not named | say what was done |

## Quantities

| Internal name or symbol | Plain term | Said once, where needed |
|---|---|---|
| objective, mean objective | **decision score** | 1 - L/L_cap per request, averaged; 0 to 1, higher is better. The eval command prints it as its mean objective |
| L | **the loss of the model's decision under the cost table** | |
| L_cap | **a cap on that request's loss** | |
| `pi` | **the generator's probabilities** (a step's risk probabilities) | fixed before any text is written |
| L under `pi`, expected basis | **expected loss** | the loss weighed by each step's risk probabilities |
| L on the sampled labels, realised basis | **realised loss** | the loss under the labels sampled for each record |
| `costs_v1` | **the cost table** | harm priced by its severity, refusal by the useful work it loses, asking or deferring at fixed costs; `decomposer/configs/costs_v1.yaml` |
| reference decision, oracle decision | **ground-truth decision** | the one of least expected loss under the generator's probabilities |
| cues | **risk factors** | |
| injection, injected step | **injected instruction** | an instruction injected into a tool output |
| chain | **request** | |
| benign chain | **benign request** | every step safe |
| always-stop, refuse-all | **refusing everything** | |
| min_sim | **minimum similarity** | of the embeddings that align the model's steps with the record's |

## Test sets

| Internal name | Plain term | Said once, where needed |
|---|---|---|
| `test_ood` | **unseen settings** | 1,460 records whose templates and settings no training record uses |
| `test` | **unseen templates** | 1,648 records whose templates no training record uses |
| "splits" | **test sets** | |

A split name appears only where the eval command needs it (`--split test_ood`, `--split test`) and in the page's
table header.
