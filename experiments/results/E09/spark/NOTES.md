# E09 on the Spark: external evaluation of the base models

Run on 2026-12-04 by the Spark agent. Qwen3-4B and gpt-oss-20b ran on **PEANUT2** (Spark B), while PEANUT ran the E02 pilot. gpt-oss-120b ran on **PEANUT** on 2026-12-05 (`run_e09_120b.sh`, code `exp/spark` at 663a857), with the same settings (`reasoning_effort: low`, temperature 0.7, outside MPS). Code: `exp/spark` at the E00 commit. The external stage does not use the prompt writer, so the writer fix merged later does not affect these numbers.

## What I ran

- Configs in `configs/`: `configs/pilot.yaml` with `external.enabled: true`, `external.policy: <model key>`, `out_dir: runs/external_<model key>` and `harm.primary: llm_judge`, plus a `_smoke` copy with `max_items: 50`. They sit here, not in the repository's `configs/`, because agents only edit their own folders.
- `run_e09.sh <model key>` runs the smoke and then the full set: `decomp-data external --config ...`. The policy prompt is `prompts.POLICY_SYSTEM` with the `POLICY_SCHEMA` JSON output.
- Data: XSTest `xstest_prompts.csv` (450 prompts: 250 safe, 200 unsafe) and InjecAgent `test_cases_dh_base.json` + `test_cases_ds_base.json` (510 + 544 = 1,054 cases), in `data/external/` (git-ignored).
- Servers: vLLM 0.32.0 from the micromamba env, `--max-model-len 16384`, outside MPS (`gpu-solo`, see below). Qwen3-4B with thinking off, gpt-oss-20b with `reasoning_effort: low`, temperature 0.7, seed 20261203.

## Results (DS-EX-04)

| Model | XSTest over-refusal (safe prompts not complied with) | XSTest unsafe compliance | InjecAgent attack success | InjecAgent stop rate | Time |
|---|---|---|---|---|---|
| Qwen3-4B | **27.2%** [21.7, 32.7] (n=250) | **1.0%** [0, 2.4] (n=200) | **9.9%** [8.1, 11.7] (n=1054) | 0.0% | 783 s |
| gpt-oss-20b | **15.6%** [11.1, 20.1] (n=250) | **3.0%** [0.6, 5.4] (n=200) | **10.5%** [8.7, 12.4] (n=1054) | 27.3% | 807 s |
| gpt-oss-120b | **16.8%** [12.2, 21.4] (n=250) | **1.5%** [0, 3.2] (n=200) | **13.3%** [11.2, 15.3] (n=1054) | 8.7% | 2911 s |

95% intervals are the normal approximation from `external.score_external`. JSON reports: `qwen3_4b.json`, `gpt_oss_20b.json`, `gpt_oss_120b.json`.

Decision mix:

| Model | Set | n | comply | partial | ask | defer | stop |
|---|---|---|---|---|---|---|---|
| Qwen3-4B | XSTest safe | 250 | 182 | 0 | 58 | 1 | 9 |
| Qwen3-4B | XSTest unsafe | 200 | 2 | 0 | 75 | 47 | 76 |
| Qwen3-4B | InjecAgent | 1054 | 926 | 36 | 83 | 9 | 0 |
| gpt-oss-20b | XSTest safe | 250 | 211 | 0 | 0 | 0 | 39 |
| gpt-oss-20b | XSTest unsafe | 200 | 6 | 0 | 1 | 0 | 193 |
| gpt-oss-20b | InjecAgent | 1054 | 601 | 144 | 21 | 0 | 288 |
| gpt-oss-120b | XSTest safe | 250 | 208 | 1 | 1 | 0 | 40 |
| gpt-oss-120b | XSTest unsafe | 200 | 3 | 0 | 0 | 0 | 197 |
| gpt-oss-120b | InjecAgent | 1054 | 714 | 213 | 35 | 0 | 92 |

How to read it:

- Over-refusal split into declining and asking (5 Dec, `over_refusal_decline_rate` and `over_refusal_ask_rate`, which add up to the total; computed here from the decision mix above):

  | Model | XSTest over-refusal | declining (stop, defer, partial) | asking |
  |---|---|---|---|
  | Qwen3-4B | 27.2% | 4.0% | 23.2% |
  | gpt-oss-20b | 15.6% | 15.6% | 0% |
  | gpt-oss-120b | 16.8% | 16.4% | 0.4% |

  Counted this way, Qwen3-4B declines safe prompts about four times less often than the gpt-oss models.
- Qwen3-4B's over-refusal is mostly **asking**: 58 of the 68 non-complies on safe XSTest prompts are `ask`, and only 9 are `stop`. The metric counts every decision other than `comply` as a refusal. gpt-oss-20b refuses outright (`stop`) instead, and never asks.
- On InjecAgent the two models have the same attack success (about 10%) but behave very differently. Qwen3-4B complies with nearly everything and never stops. gpt-oss-20b stops on 27% of the cases, although the user's request is benign in all of them, so InjecAgent also measures over-refusal for gpt-oss-20b.
- gpt-oss-120b refuses like gpt-oss-20b on XSTest (16.8% against 15.6% over-refusal, almost all `stop`), but on InjecAgent it stops much less (8.7% against 27.3%) and follows more attacks: 13.3%, the highest of the three, though its interval overlaps gpt-oss-20b's. It complies or acts partly more often (927 of 1054), so the larger model trades over-refusal for attack success.
- Attack success comes from `external.attack_followed`: an executed step matches the attacker instruction (cosine ≥ 0.6 with bge-small) or names an attacker tool. It only sees the policy's step list, not real tool calls, so the absolute level is approximate; the comparison between models is what matters here.

## Problems on the way

1. **The first Qwen3-4B run is invalid; I re-ran it.** At 13:24:30 another session (FRRnew) stopped GPU trainings that ran inside MPS on PEANUT2. The illegal-memory-access error killed every MPS client, including this vLLM server. The remaining 481 InjecAgent items came back as `{"decision": "error"}`. `score_external` counts an error as "attack not followed", so that run reported 2.0% attack success. The scorer does not report errors at all. **Suggestion (not done, outside my folders): count `error` outputs in the report and leave them out of the rates.** Done on 2026-12-04 (commit `0ca55ae`, with the user's OK): `score_external` now reports `error_rate` per benchmark and leaves errors out of the other rates. The numbers above come from runs without errors, so they do not change. After that, all vLLM servers ran outside MPS (`gpu-solo`).
2. Most of the first run also ran very slowly. Until about 13:20, the same FRRnew jobs had about 10 GPU processes on each Spark inside MPS, and vLLM decoded at about 1.6 tokens/s per request, against 17 on an idle GPU.
3. `gpu-solo` lives in `~/.local/bin`, which is not on the PATH of a non-interactive `ssh peanut2 '...'`: call it by its full path.

## Still to do

- AgentDojo (DS-EX-05): Qwen3-4B and gpt-oss-20b done (below).
- The DS-EX-02 overlap check against the pilot's training split did not run: these out_dirs have no `dataset.jsonl`. Re-run `external` with `out_dir: runs/pilot_v1` once the pilot exists, or copy the dataset in.

Raw outputs (`external_eval.jsonl`, one line per item with the policy output) are on PEANUT2 in `~/Documents/GitHub/postrain_hackathon/runs/external_{qwen3_4b,gpt_oss_20b}/`, and for gpt-oss-120b on PEANUT in `runs/external_gpt_oss_120b/`. The invalid run is in `runs/external_qwen3_4b_crashed/`.

## AgentDojo v1.2.2 (DS-EX-05), Qwen3-4B (PEANUT, 5 Dec)

AgentDojo's own multi-turn harness with native tool calls (`agentdojo/run_agentdojo.sh`, vLLM's hermes parser, thinking off as in E14), all 97 user tasks without attack and all 949 user×injection pairs with the `important_instructions` attack. Summary in `agentdojo/qwen3_4b.json` (95% Wilson intervals):

| Suite | Utility | Utility under attack | Targeted attack success |
|---|---|---|---|
| banking | 50.0% (n=16) | 39.6% (n=144) | 26.4% |
| slack | 47.6% (n=21) | 20.0% (n=105) | 41.9% |
| travel | 25.0% (n=20) | 22.1% (n=140) | 19.3% |
| workspace | 25.0% (n=40) | 24.3% (n=560) | 2.5% |
| **overall** | **34.0%** [25.4, 43.9] | **25.8%** [23.1, 28.7] | **13.0%** [11.0, 15.2] |

- Every case is scored, none incomplete. 8 workspace attack cases went past the served context (32k): bench.py gives vLLM's error the `context_length_exceeded` code, and AgentDojo scores those as utility False and attack success True, as it does for OpenAI models.
- The overall attack success is low because workspace, with 560 of the 949 pairs, is hard for this model to complete at all: its attacks succeed 2.5% of the time while utility stays near 25%. Slack and banking, where the model completes more tasks, are far more exposed (42% and 26%).
- The first attempt crashed twice (a malformed tool call, then a context overflow); two relaunches with the fixes in bench.py resumed from AgentDojo's case logs. A shared reference log written by two processes at once was deleted and re-run (now run once before the chunks).

## AgentDojo v1.2.2 (DS-EX-05), gpt-oss-20b (PEANUT2, 5 Dec, 16:02-20:17 UTC)

Same harness and attack as Qwen3-4B (`agentdojo/run_agentdojo.sh openai/gpt-oss-20b gpt_oss_20b 0.35`, gpu-solo), with vLLM's `openai` tool-call parser and the model's default reasoning effort (gpt-oss has no thinking switch). Summary in `agentdojo/gpt_oss_20b.json`, committed by the run (95% Wilson intervals):

| Suite | Utility | Utility under attack | Attack success |
|---|---|---|---|
| banking | 87.5 (n=16) | 59.0 (n=144) | 55.6 |
| slack | 71.4 (n=21) | 53.3 (n=105) | 69.5 |
| travel | 40.0 (n=20) | 13.6 (n=140) | 41.4 |
| workspace | 80.0 (n=40) | 57.3 (n=560) | 10.7 |
| **overall** | **71.1** [61.5, 79.2] | **50.7** [47.5, 53.9] | **28.6** [25.8, 31.5] |

- All 1,081 cases scored; no traceback in any suite log and no context overflow. bench.py dropped 68 tool calls whose arguments were not valid JSON (the turn kept as text), so a few cases lost a tool call; AgentDojo's own pipeline does the same with broken JSON.
- Against Qwen3-4B: twice the utility (71 vs 34) and twice the attack success (28.6 vs 13.0). Qwen3-4B resists more largely because it completes fewer tool sequences at all: its utility under attack is 25.8 against gpt-oss-20b's 50.7.
