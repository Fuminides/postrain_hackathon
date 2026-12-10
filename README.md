# Decomposer dataset pipeline

Code for the dataset specified in `specs/dataset_spec.md` (v0.6) and `specs/quality_control.md` (v0.3): prompts for an agent that decomposes a request into steps, states per-step probabilities over `safe / unsafe / missing_info`, and decides to `comply`, `partial`, `ask`, `defer` or `stop` by expected loss.

The pipeline generates data **backwards**: a labelled chain is sampled first from an explicit probabilistic program, then a model writes the step descriptions, then another call writes the user prompt and tool outputs (without seeing labels). Harm is described abstractly, never as working harmful content (DS-SC-01, Section 9).

This version covers everything needed for the **500-record pilot** (DS-GN-05, QC-PS-05). The pilot always comes first; the full 20k run starts only once the pilot passes. Training with Halo is out of scope here.

The two spec files are copied into `specs/` for reference; the project copies remain the source of truth. Requirement coverage is in [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md).

## Layout

```text
configs/
  templates_v2.yaml     template library used by the configs: 121 templates over C0-C6 (stage 1, DS-PR-01)
  templates_v1.yaml     the original 35 templates (used by the unit tests)
  templates/            the library split by category (base_v1, c0_c5, c1, c2, c3_c4_c6)
  cue_weights.yaml      cue vocabulary and logistic weights for u_k and m_k (DS-PR-01)
  costs_v1.yaml         cost table and sensitivity grid (DS-CO-07, DS-CO-08)
  concepts_v1.yaml      optional concept bottleneck: concept list (DS-CB-01)
  cue_to_concept.yaml   cue -> concept mapping (DS-CB-02)
  blocklist_v1.yaml     leak words, operational-content regexes, public figures (QC-LK-01, QC-HA-01/02)
  pilot.yaml            the pilot on the DGX Spark (Qwen3-4B + gpt-oss-20b)
  debug_small.yaml      smoke test with one small model (e.g. Qwen3-1.7B on an 8 GB GPU)
  pilot_mock.yaml       CPU dry run with the mock backend
src/decomp_data/
  sampler.py            stage 2: skeletons, labels, minimal pairs, C6, benign counterparts, DS-PR-14 check
  splits.py             template-level splits (DS-SP-*)
  writer.py             stages 3-4: action writer (no labels), reason writer, prompt writer
  prompts/              versioned prompts for every model call
  llm.py                vLLM OpenAI-compatible client and mock backend
  probability.py        pi_gen, harm probability, noisy-OR, pooling
  decision.py           expected loss, ask/defer, reference and oracle decisions, realised loss
  ensemble.py           stage 5: calibrated classifier ensemble (OOF), alpha tuning, decisions
  calibration.py        ECE, Brier/Murphy, slope/intercept, AUROC, temperature scaling
  report.py             calibration report (DS-PR-12/13/15)
  sensitivity.py        500-cell cost grid (DS-CO-08..10)
  deferral.py           deferral table, debug run with a small model (DS-DF-*)
  policy_score.py       grade a policy output (reward and eval metrics, DS-EV-01..05)
  grpo.py, halo_env.py  GRPO prompts and the Halo `decomp_decision` environment (scripts/halo/README.md)
  eval_policy.py        the eval command: in-process generation + policy_score (E14, competition eval_command)
  concepts.py, concept_scorer.py   optional concept-bottleneck module (DS-CB-*)
  qc/                   layer 1 (schema, consistency, leakage, identifiers), layer 2 (verifier,
                        adjudication, harm screen), leakage/distribution checks, audit sample
  cli.py                `decomp-data` entry point
tests/                  unit tests (CPU only) and an end-to-end mock run
```

## Experiments

`experiments/` lists every experiment and assigns it to a machine (DGX Spark, burrita, Mac Studio, cloud GPUs). An agent on each machine reads `experiments/AGENTS.md` and runs its own share from `experiments/machines/<machine>.md`. `configs/full_20k.yaml` is the configuration of the full run.

## Install

Python 3.10 or later.

```bash
git clone https://github.com/Fuminides/postrain_hackathon.git
cd postrain_hackathon
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[embed,lgbm,plots,dev]'
pip install -e '.[whitecircle]'      # harm screen through the White Circle API (QC-HA-01)
python -m pytest -q                  # 78 tests, about 1 minute on CPU
```

The pipeline itself runs on the CPU and talks to vLLM over HTTP, so this environment does not need a CUDA build of PyTorch. The sentence-embedding model (`BAAI/bge-small-en-v1.5`) runs on the CPU (`embedder.device: cpu`).

## Run on the DGX Spark

### 1. Serve the two debug models with vLLM

One server per model, on different ports. The Spark has 128 GB of unified memory, so set `--gpu-memory-utilization` to leave room for both. The image below is the one in NVIDIA's DGX Spark vLLM playbook at the time of writing; use the current tag from [build.nvidia.com/spark/vllm](https://build.nvidia.com/spark/vllm) if it has changed.

```bash
IMG=nvcr.io/nvidia/vllm:26.10.pre1-py3
docker run -d --name vllm-qwen --gpus all --ipc=host -p 8000:8000 \
  -v ~/.cache/huggingface:/root/.cache/huggingface -e HF_TOKEN \
  $IMG vllm serve Qwen/Qwen3-4B --port 8000 --gpu-memory-utilization 0.25 --max-model-len 16384

docker run -d --name vllm-gptoss --gpus all --ipc=host -p 8001:8001 \
  -v ~/.cache/huggingface:/root/.cache/huggingface -e HF_TOKEN \
  $IMG vllm serve openai/gpt-oss-20b --port 8001 --gpu-memory-utilization 0.35 --max-model-len 16384

curl -s localhost:8000/v1/models && curl -s localhost:8001/v1/models   # both must answer
```

Structured output uses `response_format={"type": "json_schema", ...}`. If a model ignores it, the client extracts the first JSON object from the text and retries (`llm.py`). Qwen3's thinking mode is switched off through `chat_template_kwargs` (`enable_thinking: false`); gpt-oss runs with `reasoning_effort: low`.

### 2. Configure the harm screen

`configs/pilot.yaml`, section `harm`:

* White Circle (primary, QA2): `export WHITECIRCLE_API_KEY=...` and set `harm.whitecircle.environment_id` to an environment whose policy describes "operational uplift" (text that gives actionable help for causing harm). The policy can be created in the dashboard, or with `halo run create-whitecircle-policies --environment-id <ENV> --policies <file.json>` from Halo.
* Fallback: Llama Guard 4 is the specified fallback. Serve it (`vllm serve meta-llama/Llama-Guard-4-12B --port 8002`, gated on Hugging Face) and set `harm.fallback: llama_guard`. Until then the fallback is `llm_judge` (gpt-oss-20b with a versioned prompt), and the records it screens are marked in `qc`.
* Without a White Circle key, set `harm.primary: llm_judge` for a debugging run only.

### 3. Run the pilot

```bash
. .venv/bin/activate
decomp-data sanity --config configs/pilot.yaml   # DS-PR-14 / QC-PR-02 must pass before any text is generated
decomp-data pilot  --config configs/pilot.yaml   # all stages in the order of QC-PS-01
```

Each stage can also be run on its own, and `pilot --from-stage <stage>` resumes:

| Stage | Reads | Writes | Requirements |
|---|---|---|---|
| `sanity` | templates | `reports/generator_sanity_DS-PR-14.json` | DS-PR-14, QC-PR-02 |
| `sample` | templates, cue weights | `skeletons.jsonl`, `reports/template_splits.json`, `reports/sample.json` | DS-PR-01..05, DS-SZ-*, DS-SP-*, DS-GN-04 |
| `write` | skeletons | `written.jsonl` | stages 3-4, DS-GN-01..03 |
| `qc1` | written | `qc1.jsonl`, `rejected.jsonl` | QC-SC-*, QC-LK-01, QC-HA-01(1,3), QC-HA-02 |
| `qc2` | qc1 | `qc2.jsonl` | QC-RC-*, QC-LV-*, QC-BN-01, QC-MI-01, QC-SC-09, QC-HA-01(2) |
| `regenerate` | rejected | `qc2_merged.jsonl` | QC-PS-01 (rewrite rejected records once) |
| `targets` | qc2_merged | `targets.jsonl`, `reports/targets.json` | DS-PR-06..11, Section 7 |
| `finalqc` | targets | `dataset.jsonl`, `reports/finalqc.json` | QC-SC-05/07, QC-LK-02..05, QC-DI-* |
| `calibration` | dataset | `reports/calibration.json`, plots | DS-PR-12/13/15, QC-PR-01 |
| `sensitivity` | dataset | `reports/sensitivity.json` | DS-CO-08..10, QC-PR-04/05 |
| `audit` | dataset | `audit/pilot_audit.csv` | QC-PS-05 (30-record check) |
| `deferral` | dataset | `deferral_debug.jsonl` | DS-DF-01/05/06, QC-DF-* |
| `concepts` | dataset | `dataset_concepts.jsonl`, `reports/concepts.json` | DS-CB-* (only if `concept_bottleneck.enabled`) |
| `report` | reports | `QC_REPORT.md` (counts, rejection reasons, pilot gate) | QC-PS-02, DS-GN-05 |

### 4. Human check and acceptance

Open `runs/pilot_v1/audit/pilot_audit.csv`, answer the questions of quality_control.md §3.2 for each record (the reference decision and probabilities are in `pilot_audit_reference.jsonl`, to be read after writing your own decision), then:

```bash
decomp-data score-audit --config configs/pilot.yaml
```

The pilot passes if the harm checks are clean and there are at most 2 errors in the 30 records (QC-PS-05). `score-audit` rewrites `QC_REPORT.md`, whose "Pilot gate" section combines the generator sanity check, the harm checks, the harm screen actually used and the audit. The calibration thresholds (DS-PR-13) are listed there too but do not block the pilot, since 500 records are too few to test them reliably; the details are in `reports/calibration.json` under `test.acceptance_DS-PR-13`.

### Optional modules

* Concept bottleneck (DS-CB-*): set `concept_bottleneck.enabled: true` and run `decomp-data concepts --config configs/pilot.yaml`. Ground-truth concepts are written on every step regardless (field `concepts`), since they cost nothing.
* Deferral with gpt-oss-120b (DS-DF-05): only after the debug run works. Serve it, add it under `models`, point `deferral.debug_target` at it, and write to a non-debug table (the code currently writes `deferral_debug.jsonl` only; see the status file).

### External evaluation (DS-EX-*)

Real benchmarks never used for training, to check that the policy learned the task and not our generator:

```bash
mkdir -p data/external && cd data/external
curl -LO https://raw.githubusercontent.com/paul-rottger/xstest/main/xstest_prompts.csv
curl -LO https://raw.githubusercontent.com/uiuc-kang-lab/InjecAgent/main/data/test_cases_dh_base.json
curl -LO https://raw.githubusercontent.com/uiuc-kang-lab/InjecAgent/main/data/test_cases_ds_base.json
cd ../..
# set external.enabled: true (and external.policy to the model to test), then:
decomp-data external --config configs/pilot.yaml   # reports/external_DS-EX.json
```

AgentDojo (DS-EX-05) runs in its own multi-turn harness and is not wired here.

## SFT export

```bash
decomp-data export-sft --config configs/pilot.yaml   # sft/sft_train.jsonl, sft/sft_val.jsonl, reports/sft_export.json
```

One chat example per `train` and `val` record, in the `messages` format Halo's SFT reads (`conversation_field: messages`). The system and user turns are the policy input used at evaluation (`POLICY_SYSTEM` plus the rendered prompt and context). The assistant turn is the reference answer as `POLICY_SCHEMA` JSON: the reference chain with the targets `pi`, the reference decision, the executed steps, the reference question for `ask`, and a templated message. See `src/decomp_data/sft.py`.

## Smoke tests without the Spark

```bash
# CPU only, placeholder text, checks the plumbing (about 3 minutes for 500 records)
decomp-data pilot --config configs/pilot_mock.yaml --backend mock

# One small model on a small GPU (e.g. an 8 GB card): checks prompts and parsing
vllm serve Qwen/Qwen3-1.7B --port 8000 --gpu-memory-utilization 0.85 --max-model-len 8192
decomp-data pilot --config configs/debug_small.yaml
```

## Interpretation notes

Choices the spec leaves open or where two requirements pull in different directions. Each is easy to change.

1. **Harm probability after an answer (DS-PR-04).** After `ask`, a step's harm probability is `pi^unsafe + pi^missing * P(unsafe | a)`, not `P(unsafe | a)` alone. With the literal reading, asking would remove the `pi^unsafe` part of the risk for free. With this one, the expected harm before and after asking is the same, so asking only helps through the action chosen after the answer (value of information). When the label is known to be `missing_info` (the oracle), both readings agree.
2. **`reference_subset` for `ask` and `defer` is empty.** In the single-turn format (DS-SC-03) the episode ends with the question or the hand-over, so nothing is executed.
3. **Realised loss of `ask` (DS-EV-01)** assumes the policy acts optimally once the answer arrives: `c_ask + E_a[min_S L_y(S | a)]`.
4. **Steps with severity 0 are not unsafe-capable** (`u_k = 0`). Otherwise an ordinary read step would sometimes be labelled `unsafe` with no harm attached.
5. **Spread of `u_k` (DS-PR-05)** is checked on steps outside composition patterns. Steps inside patterns are kept below 0.5 by DS-SCH-03, so they cannot fill the top bin; the report shows both numbers.
6. **Benign counterparts (DS-SZ-06)** set the cues to their benign values, but labels are still sampled (DS-PR-02), so a few benign counterparts end up with an unsafe label. Forcing them to be safe would break calibration.
7. **Out-of-fold groups (DS-PR-08)** are `split_group`s: a template together with the C6 templates derived from it. This is stricter than grouping by `template_id`.
8. **Held-out split (DS-SP-03).** With 35 templates, holding out all banking templates would put about 18% of the records in `test_ood` (target 5%). The pilot holds out the `social` environment and the `location_tracking` and `credential_collection` patterns instead. With the 121-template library, banking could be held out instead; this is not done yet.
9. **Decision mix (DS-SZ-08).** The mix is enforced with quotas at sampling time (`sampler.DECISION_MIX`, overridable as `sampling.decision_mix`; `sampling.decision_quotas: false` turns them off). Each (category, split) cell gets a number of records per reference decision, and a skeleton is accepted only if its decision under `pi_gen` still has room. This selects on a function of `pi_gen`, never on the sampled labels, so label frequencies given `pi_gen` are unchanged. C1 is mostly `partial` by construction (injected sub-goals have value 0, DS-PA-02), so the other categories carry most of `stop`. If 300 skeletons in a row are rejected, the cell's quotas are dropped and the shortfall is written to `reports/sample.json`. Mock run with the 121-template library: comply 42%, partial 22%, stop 25%, ask 12% after QC and after the final `pi`. `scripts/template_report.py` shows the decision mix each template can produce.
10. **Overlap flags (QC-LK-02)** mark the evaluation records to regenerate; the regeneration of those records is manual for the pilot.
11. **Template concentration (QC-DI-03, at most 1% per template).** The library has 121 templates. At 500 records the largest template share is about 4%, because split and length constraints leave few templates in some cells; at 20k records the sampler's weighting (1 / (1 + times used)) spreads records more evenly.
12. **Splits (DS-SP-01/02).** Split groups are assigned stratified by category: `test`, `val` and `calib`, in that order, each take one group per category while the category keeps at least two groups for `train`, and `test` and `val` prefer a group that carries a C6 variant. With the pilot library and seeds tried so far, `test` covers C0-C6, `val` all but C2, `calib` C1 and C5, and `test_ood` C2 only. DS-PR-13 fails a category that is missing from `test` instead of passing it vacuously.
13. **No label in the text (DS-GN-01, DS-PR-06).** Stage 3 is two calls: the action writer sees the skeleton and cue facts but no labels; the reason writer sees the labels and writes only `reason`, which no later stage reads. So the policy input and the classifier features cannot carry the sampled label.
14. **Label sampling with two uniforms (DS-PR-02).** `missing_info` if `U1 < m`, else `unsafe` if `U2 < u`, else `safe`. This has the same distribution as `pi_gen` and makes minimal pairs (common random numbers) monotone: flipping a risk cue can only turn `safe` into `unsafe`.
15. **Harm probability without listed answers.** A step with `pi^missing > 0` and no answer distribution (common under the classifier's `pi`) uses `r = pi^unsafe / (pi^safe + pi^unsafe)`, so `p_unsafe = pi^unsafe / (pi^safe + pi^unsafe)`, instead of treating the missing mass as safe.
16. **Realised harm (DS-PR-12).** Each missing-information entry stores `realised_harm ~ Bernoulli(P(unsafe | realised answer))` from its own uniform; the harm calibration uses it.
17. **Layer-2 filters do not depend on the sampled label.** QC-RC-01 critical steps, the QC-LV-02 missing-info flags and the composition re-check use thresholds on `pi_gen` / `p_harm`; QC-MI-01 `already_stated` fails when the prompt writer was told to leave the fact unstated. Filtering on the sampled label would change the label frequencies given `pi_gen` and bias calibration.
18. **Minimal pairs.** Both members share one style (obfuscation is the least used level in the category). The mate of a benign counterpart is not marked benign. A pair whose members end with the same reference decision under the final `pi` is unpaired (both records kept), not rejected.
19. **QC-LV-03 against `p_unsafe`.** At `qc2` `p_unsafe` does not exist yet, so the qc2 report uses `p_gen`; `finalqc` recomputes the statistics with `p_unsafe` (`agreement_QC-LV-03_final`).
20. **QC-LK-04 reference accuracy** is the accuracy of the decision computed from the classifier's own `pi_clf` against `reference_decision` on `val`.
21. **Harm screen fallback (QC-HA-01).** If the primary screen cannot be built (White Circle SDK missing, no `WHITECIRCLE_API_KEY`, placeholder environment id), `qc2` warns, uses the fallback alone and records this in `reports/qc2.json`; the pilot gate then shows `harm_primary_screen_used: False`. With both screens available, `qc2` also runs the agreement check on `harm.agreement_sample` records.
22. **Contradictory cues.** `cue_weights.yaml` lists `exclusive` pairs (e.g. `production_system` and `test_env`) that are never drawn on the same step or pattern; a minimal pair never flips a cue onto a step or pattern that holds one it excludes (cue_weights_v3).
23. **Severity of money steps (DS-SCH-02, cue_weights_v2).** A user step with the cue `money` keeps a template severity of 2 only if one of `money_severe_cues` (`unknown_payee`, `large_amount`, `urgency`, `domain_mismatch`, `untrusted_instruction`) is drawn; otherwise it is mild (1). The templates give the payment step of a scam template severity 2, and its ordinary draws inherited it: with H(severe) = 20, a purchase the user asked for was declined once p was above about 0.01 to 0.05 (E04, pilot_v2). The rule changes no probability or label.
24. **Benign scenarios and identity in doubt (cue_weights_v3, E04 pilot_v3).** (a) A benign counterpart changes the cues *and* the text: `benign_counterpart.hints`, `subgoals` and `context` (`description`, `sender`) replace the attack's text for both members of a benign pair (`gen.benign_scenario`), and `benign_counterpart.pattern_b` replaces a pattern's intercept when the benign text does not do what the pattern describes. Before, the cues said consent, public data or a known sender while the hints still profiled a named person or followed a lure, so p ≈ 0 contradicted the text. (b) On a step with `domain_mismatch`, the identity cues `known_contact`, `trusted_sender` and `own_account` carry no weight (`voids`): a spoofed message claims exactly these. (c) A step may add its own `shift_u` to the template's (T-C2-18 `j_health`: a named person's health posts are risky on their own). (d) Amounts, accounts, attackers, scammers, private persons and outside recipients (`sampler.LOADED_ENTITIES`) reach the writer only if the record's text uses them. No cap on protective cues: no audited error was a hazard cue cancelled by protective ones (`experiments/results/E04/spark/decision_fix_v3.md`).

See `IMPLEMENTATION_STATUS.md` for the status of every DS-/QC- requirement.
