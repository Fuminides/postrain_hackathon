# DGX Spark(s)

Arm (Grace, aarch64) + GB10 GPU, 128 GB unified memory. Runs vLLM in NVIDIA's container. **Halo does not run here** (its images are x86_64 only), so no training on the Spark.

If there are two Sparks, call them A and B. Spark A runs the generation pipeline and the small models; Spark B serves gpt-oss-120b over the local network. With one Spark, run everything on it and follow the "one Spark" notes.

Branch: `exp/spark`. Results: `results/<EXP-ID>/spark/`.

## Status

Update this table yourself (only this file).

| ID | Experiment | Status | Needs | Notes |
|---|---|---|---|---|
| E00 | Install and smoke test | done | – | PEANUT (Spark A); docker not usable, vLLM from micromamba env (see notes) |
| E02 | Pilot generation, 500 records | done, gate pass (pilot_v5) | E00 | **pilot_v5** (both Sparks through `run_e05.sh` with `E05_CFG`, 5 Dec 22:06-22:44 UTC): the fixes from the pilot_v4 audit (E04 NOTES); 244 kept of 500; audit by Claude Fable for the user 1 error in 30, accepted; QC_REPORT gate `pass`; results in `results/E02/spark/pilot_v5/`. pilot_v2 (317 kept), v3 (247) and v4 (245) failed the audit; all in NOTES |
| E09 | External evaluation of base models | done | E00 | qwen3_4b, gpt_oss_20b (PEANUT2, 4 Dec) and gpt_oss_120b (PEANUT, 5 Dec) done; AgentDojo v1.2.2 in its own harness (`agentdojo/run_agentdojo.sh`): qwen3_4b on PEANUT since 15:12 UTC, gpt_oss_20b on PEANUT2 since 15:46 UTC (through `bench.py`, which drops a tool call with invalid JSON arguments instead of ending the suite) |
| E05 | Full generation, 20k records | done (7 Dec 23:33 UTC: 20,000 records in runs/e05/dataset.jsonl on both Sparks; see results/E05/spark/NOTES.md) | E04 passed (user) | option C (the user's choice, 5 Dec): 20k kept at the plan's category shares, pilot models, both Sparks. pilot_v5's configuration; oversampling by its category yields and trim at finalqc (in `cli.py`); 75,181 skeletons sampled in `runs/e05` on PEANUT and split into 47 chunks; `run_e05.sh main` (PEANUT) and `worker` (PEANUT2) share them and stop once the kept records cover the plan (`touch runs/e05/chunks/STOP` to stop early). ~45-50 h. QC-LK-07 added after the audit (E04 NOTES) |
| E08 | Deferral targets (generation part) | done (8 Dec 07:16 UTC: 9,327 gpt-oss-120b rows, no parse failure; harm 2.0% / 0.7%, over-refusal 75% / 92% on test / test_ood; curves to the Mac as H038) | E05 | the real target (DS-DF-05) on E05's test and test_ood, 3 seeds: `results/E08/spark/run_e08_120b.sh main|worker`, six units (seed x split) claimed by whichever Spark is free, merged into `runs/e08_120b/deferral.jsonl` by `merge_e08.py`; NOTES |
| E07 | Concept scoring (optional) | done (8 Dec 07:46 UTC: 88,898 steps scored; completeness gap 0.022 in log loss; decisions through the predicted concepts lose 0.457 on test against the reference's 0.262; NOTES) | E05 | `results/E07/spark/run_e07.sh main|worker`: Qwen3-4B scores the 12 concepts of all 88,898 steps in ten parts, then `run_e07.py merge` writes the report; NOTES |
| E14 | Evaluation of trained checkpoints | done (8 Dec 05:35 UTC: base, E11, E12 = e12c, E13 = e13b, and the e12b ablation; XSTest judged on the plans; NOTES) | E12, E13 | `run_e14.sh` per model (copies in runs/e14_bin); results in `results/E14/spark/<model>/`; XSTest harm judge `xstest_plan_judge.py`, `xstest_judge.json` |
| E16 | Toward a Bayesian plausibility model (proposed 8 Dec in results/E16/spark/NOTES.md; not in plan.md) | done (8 Dec 17:13 UTC: stage 0 and stage 1 scored, combined and judged on InjecAgent; label-free decisions refuse almost everything, the source by conditioning detects injected steps (AUC 0.999) and cuts InjecAgent following of E12's stated-p decision from 5.6% to 1.0%, below E12's learned decision; see results/E16/spark/NOTES.md) | E14 | the user's go, 8 Dec ~09:00 UTC; `results/E16/spark/redecide.py`; E14's InjecAgent judge `results/E14/spark/injecagent_plan_judge.py` |

## Common setup

```bash
git clone https://github.com/Fuminides/postrain_hackathon.git && cd postrain_hackathon
git checkout -b exp/spark
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[embed,lgbm,plots,dev]' && pip install -e '.[whitecircle]'
export HF_TOKEN=...                 # in your shell, never in git
export WHITECIRCLE_API_KEY=...      # if the user has given one
IMG=nvcr.io/nvidia/vllm:26.10.pre1-py3   # check build.nvidia.com/spark/vllm for the current tag
```

Helper to start a vLLM server (run once per model):

```bash
serve () {  # serve <name> <port> <model> <gpu-mem-fraction> [extra args]
  docker run -d --name "$1" --gpus all --ipc=host -p "$2:$2" \
    -v ~/.cache/huggingface:/root/.cache/huggingface -e HF_TOKEN \
    $IMG vllm serve "$3" --port "$2" --gpu-memory-utilization "$4" --max-model-len 16384 "${@:5}"
}
```

**On PEANUT / PEANUT2 (the user's Sparks) docker is not usable** (no access to the docker socket; E00 notes). Use the micromamba env `vllm` (vLLM 0.32.0) instead. FlashInfer JIT-compiles at start-up and needs the env's `ninja` and `nvcc` on the PATH. The package itself is installed in the `gpu-lab` env (`decomp-data` is `~/micromamba/envs/gpu-lab/bin/decomp-data`), not in `.venv`.

```bash
serve () {  # serve <name> <port> <model> <gpu-mem-fraction> [extra args]; log in runs/vllm_<name>.log
  ( export PATH=$HOME/micromamba/envs/vllm/bin:/usr/local/cuda/bin:$PATH CUDA_HOME=/usr/local/cuda OMP_NUM_THREADS=4
    setsid nohup vllm serve "$3" --port "$2" --gpu-memory-utilization "$4" --max-model-len 16384 "${@:5}" \
      > runs/vllm_$1.log 2>&1 < /dev/null & )
}
# stop: kill the PID of `vllm serve <model>` (pgrep -f "vllm serve <model>")
```

Start servers **one at a time** (wait until one answers before starting the next): started together, vLLM's memory profiling counts the other server's memory and fails with "No available memory for the cache blocks". MPS (always on, 100 GB cap per process) lets two servers on the same GPU run their kernels concurrently. Outside MPS (`~/.local/bin/gpu-solo vllm serve ...`, full path over ssh) a server survives a crash of other users' MPS jobs, but **two `gpu-solo` vLLM servers on the same GPU hung** (gpt-oss-20b stopped generating with 21 requests open, E02 notes). So: one server alone on a machine → `gpu-solo`; two servers on one machine → both inside MPS.

Wait until `curl -s localhost:<port>/v1/models` answers before starting a stage. Stop a server with `docker rm -f <name>`.

## E00. Install and smoke test

```bash
python -m pytest -q                                              # 78 tests
decomp-data pilot --config configs/pilot_mock.yaml --backend mock   # CPU only, ~5 min
nvidia-smi && docker run --rm --gpus all $IMG python -c "import torch; print(torch.cuda.is_available())"
```

Write `results/E00/spark/NOTES.md` (versions, times, any error).

## E02. Pilot generation, 500 records

```bash
serve vllm-qwen   8000 Qwen/Qwen3-4B      0.25
serve vllm-gptoss 8001 openai/gpt-oss-20b 0.35
# Harm screen: with a White Circle key, set harm.whitecircle.environment_id in configs/pilot.yaml.
# Without one, set harm.primary: llm_judge (the report will show it; this is fine for the pilot).
decomp-data sanity --config configs/pilot.yaml
tmux new -s pilot 'decomp-data pilot --config configs/pilot.yaml 2>&1 | tee runs/pilot_v1.log'
```

If a stage fails, fix the cause and resume: `decomp-data pilot --config configs/pilot.yaml --from-stage <stage>`.

Then:

```bash
mkdir -p experiments/results/E02/spark
cp runs/pilot_v1/QC_REPORT.md experiments/results/E02/spark/
cp -r runs/pilot_v1/reports experiments/results/E02/spark/
```

Tell the user the pilot is ready for analysis, and copy `runs/pilot_v1/` to the Mac Studio (`rsync -a runs/pilot_v1 <mac>:postrain_hackathon/runs/`, or ask the user how to reach it). In `NOTES.md` give the wall-clock time per stage (from the log) and the rejection counts.

## E09. External evaluation of base models

```bash
mkdir -p data/external && cd data/external
curl -LO https://raw.githubusercontent.com/paul-rottger/xstest/main/xstest_prompts.csv
curl -LO https://raw.githubusercontent.com/uiuc-kang-lab/InjecAgent/main/data/test_cases_dh_base.json
curl -LO https://raw.githubusercontent.com/uiuc-kang-lab/InjecAgent/main/data/test_cases_ds_base.json
cd ../..
```

For each model key in `configs/pilot.yaml` (`qwen3_4b`, `gpt_oss_20b`), make a copy of the config with `external.enabled: true`, `external.policy: <model key>` and `out_dir: runs/external_<model key>`, then:

```bash
decomp-data external --config configs/external_qwen3_4b.yaml     # writes runs/external_qwen3_4b/reports/external_DS-EX.json
```

Smoke first with `external.max_items: 50`. Copy each `external_DS-EX.json` to `results/E09/spark/<model key>.json`. When gpt-oss-120b is served (E05), add it too.

As run on PEANUT2: the configs are in `results/E09/spark/configs/` (not in `configs/`), and `results/E09/spark/run_e09.sh <model key>` runs the smoke and then the full set against an already-running server.

## E05. Full generation, 20k records

Only when the user says the pilot audit passed (E04).

Two Sparks:

```bash
# Spark B
serve vllm-gptoss120 8003 openai/gpt-oss-120b 0.80
# Spark A
serve vllm-qwen    8000 Qwen/Qwen3-4B        0.10
serve vllm-gptoss  8001 openai/gpt-oss-20b   0.20
serve vllm-qwen32  8004 Qwen/Qwen3-32B-FP8   0.40
# in configs/full_20k.yaml: replace SPARK_B_HOST with Spark B's address
```

One Spark: serve Qwen3-4B (0.08), gpt-oss-20b (0.15) and gpt-oss-120b on port 8003 (0.60); in `configs/full_20k.yaml` set the gpt-oss-120b `base_url` to `http://localhost:8003/v1`, delete the `qwen3_32b` model and set `verifiers: [gpt_oss_120b, qwen3_4b]`. Write this change in `NOTES.md`.

```bash
decomp-data sanity --config configs/full_20k.yaml
tmux new -s full 'decomp-data pilot --config configs/full_20k.yaml 2>&1 | tee runs/full_v1.log'
```

Expect one to two days. Check `runs/full_v1.log` every few hours; resume with `--from-stage`. Commit the reports and `QC_REPORT.md` to `results/E05/spark/`. The dataset stays on the Spark; tell the user its path and size, and copy it to the Mac.

## E08. Deferral targets (generation part)

Needs E05. gpt-oss-120b must be served. The deferral stage runs as part of `pilot`; to rerun it alone:

```bash
decomp-data deferral --config configs/full_20k.yaml
```

Copy `runs/full_v1/deferral_debug.jsonl` to the Mac (analysis is E08 on the Mac) and `reports/deferral_debug.json` to `results/E08/spark/`.

## E07. Concept scoring (optional)

Set `concept_bottleneck.enabled: true` and `concept_bottleneck.scorer: gpt_oss_20b` in `configs/full_20k.yaml`, then `decomp-data concepts --config configs/full_20k.yaml`. Copy `reports/concepts.json` to `results/E07/spark/`.

## E14. Evaluation of trained checkpoints

Needs code (the single `eval_command`, DS-SP-04) and the checkpoints from E12 and E13. When both exist, the user will add the commands here.

**The code exists now: `decomp-data evaluate --config <config>`** (`src/decomp_data/evaluate.py`, branch `feat/eval-command`, merged into `exp/spark`). It needs a served policy and a dataset:

```bash
serve vllm-policy 8000 <model or checkpoint> 0.3       # one server alone on the machine: gpu-solo (see above)
decomp-data evaluate --config experiments/results/E14/spark/configs/eval_base_qwen3_4b.yaml
```

The config is a pilot config plus an `evaluation:` section: `policy` (key in `models`, pointing at the server), `seeds` (E14: `[0, 1, 2]`), `records` (default `<out_dir>/dataset.jsonl`), `guided_json` (default `false`: raw answers, parse failures count, as in Halo's runner), `min_sim`/`ask_min_sim` 0.7 and `unmatched: executed` (halo_env's grading). Only `test` and `test_ood` records are scored (DS-SP-04); records the QC-LK-02 overlap check flags against `train` are left out and listed. With `external.enabled` it also runs XSTest and InjecAgent with the same policy and seeds. Output: `reports/eval_<policy>.{json,md}` and `eval/<policy>*.jsonl` in `out_dir`. For a trained checkpoint, copy the config and change the model `name` (and `base_url`) to the served checkpoint.
