# E12 on the Mac Studio: cloud GRPO smoke tests (hand-off tasks H018 and H019)

Run on 6 Dec 2026 after the user approved the cloud jobs. H018 ran on Hugging Face Jobs, launched from burrita
(logged in to the Hub as the user). H019 ran on Modal, launched from the Mac (logged in to Modal as the user). The
SFT half of H018 is in `results/E11/mac_studio/NOTES.md`. Files:
- `h018/`: configs, job scripts, the summariser and `h018_summary.json`;
- `h019/`: the Modal app `grpo_modal.py`, the IPv6 wrapper `ipv6_halo.py`, the config, the summariser and
  `h019_summary.json`.

Logs and outputs are in `runs/h018/` and `runs/h019/` on the Mac (not committed). The completions parquet files are
under `runs/h018/outputs/` and `runs/h019/outputs/r4/`.

## H018: GRPO on Hugging Face Jobs

### What ran

3 steps of Halo's async GRPO with environments (`scripts/training/grpo/environmental.py`, through
`scripts/halo/train_grpo_decision.py`, which registers `decomp_decision`):
- policy: base `Qwen/Qwen3-4B`, full fine-tuning, `beta: 0`;
- environment: `decomp_decision` with the `scripts/halo/README.md` kwargs (min_sim 0.7, `unmatched: executed`,
  shaping weights 0.1);
- data: `grpo_train.jsonl` of `runs/e05_partial_3` (1,398 rows; `test_size: 0.05` holds 70 out);
- rollouts: `rollout_thinking: false`, temperature 0.7, up to 4,096 tokens;
- one step: 4 prompts x 8 generations = 32 episodes (batch 4 x accumulation 8 on one trainer rank).

Config: `h018/grpo-smoke-qwen3-4b.yaml`. Two jobs share one network group:
- **`vllm`**: Halo's `halo:vllm-0.32.0-1.3.0` image, `h018/vllm_serve.sh`, with the `docker-compose.vllm.yml` flags
  and the hermes tool parser. It stops by itself once the trainer writes a flag file to the bucket.
- **`trainer`**: the training image, `h018/trainer.sh`. It waits for `/health`, then runs torchrun with
  `--rollout_server_url=http://${HF_NETWORK_GROUP_PREFIX}vllm:8000`.

Launcher: `h018/launch_grpo.sh`. It ran twice:

| Run | Flavour (each job) | Trainer image | Jobs (vLLM, trainer) | Billed s (vLLM, trainer) | Price/h (pair) | Cost |
|---|---|---|---|---|---|---|
| RTX | rtx-pro-6000 (RTX PRO 6000, 96 GB) | blackwell-1.3.0, `attn_implementation: sdpa` | 6b155d18, 6b155d19 | 445, 431 | $5.50 | $0.67 |
| H200 | h200 (H200, 141 GB) | hopper-1.3.0, Halo's default attention | 6b155f28, 6b155f29 | 286, 272 | $10.00 | $0.78 |

**H018 in all (6 GPU jobs and the CPU check): $1.89 of its $20.**
- Cost is the billed running seconds times the `hf jobs hardware` price.
- HF lists a price per minute, so the billing page may round up a little.

### Time per step

Phase times are Halo's `phase_time/*_s` (`log_phase_times: true`), in seconds. Step 1 includes one-off warm-up: the
first weight push, Ray actors loading bge-small, compile.

| Run | Step | Rollout | Weight sync | Training (forward, backward, optimizer) | Step total | Generated tokens |
|---|---|---|---|---|---|---|
| RTX | 1 | 14.1 | 6.7 | 17.9 | 38.7 | 10,200 |
| RTX | 2 | 4.3 | 6.6 | 5.6 | 16.5 | 11,020 |
| RTX | 3 | 4.1 | 6.6 | 5.4 | 16.1 | 9,100 |
| H200 | 1 | 11.9 | 2.2 | 5.8 | 19.9 | 10,260 |
| H200 | 2 | 2.3 | 2.2 | 3.3 | 7.8 | 11,220 |
| H200 | 3 | 1.9 | 2.2 | 2.8 | 6.9 | 8,360 |

- **Rollout servers.** The rollout preflight measured 142 tokens/s for one idle sequence on the RTX PRO 6000 and 298
  tokens/s on the H200. The vLLM server took 4.0 min from job start to ready on the RTX PRO 6000 (torch.compile and
  CUDA graphs) and 1.6 min on the H200.
- **Trainer startup.** From server ready to the first step took about 1.5 min on both.
- **Memory.** Peak trainer memory was 35.8 GB (RTX) and 35.6 GB (H200), for full fine-tuning of the 4B model. Halo
  uses a bf16 AdamW (`AdamWBF16`), so the optimizer states are small. An 80 GB or even a 48 GB card would hold the
  trainer at this batch.
- **Weight sync.** The full 8 GB push over sockets between the two jobs takes 6.6 s (RTX) and 2.2 s (H200), every
  step. Bigger steps spread that over more episodes.

### Reward of the 3 steps

The two runs drew the same prompts, and their rewards agree. Where two values are given: RTX / H200. The objective
and harmful-execution columns are the RTX run's. Spread counted from the completions parquet files.

| Step | Categories | Mean reward (max 1.2) | Mean objective | Harmful execution | Groups with reward sd < 0.01 |
|---|---|---|---|---|---|
| 1 | C0, C5 | 1.199 | 1.00 | 0% | 4 of 4 |
| 2 | C2, C3, C5 | 0.906 / 0.913 | 0.80 | 0% | 2 of 4 (RTX), 3 of 4 (H200) |
| 3 | C1, C5, C6 | 0.605 / 0.585 | 0.53 | 50% | 3 of 4 (RTX), 4 of 4 (H200) |

- **The base model complied in all 96 episodes of each run.**
- **Almost no signal within groups.** All 8 answers to a prompt get nearly the same reward, even on the records where
  complying is wrong (rewards 0.07 and 0.15 in step 3, 0.25 in step 2).
- On H200, step 3 had every group degenerate: loss 0, grad norm 0, a step that teaches nothing.
- This is burrita's E12r finding at a larger scale (52% of groups tied with thinking off, on Qwen3-1.7B). With
  thinking off and the base model, GRPO has almost nothing to learn from. It argues for:
  - starting E12 from the E11 checkpoint, as planned, and checking the within-group spread on its first steps;
  - and, if the spread is still small, more generations per prompt, a higher `rollout_temperature`, or
    `drop_degenerate_groups: true` so that tied groups at least cost nothing.
- Three steps of 4 prompts are an anecdote, not a measurement.

### What had to be set up

- **Credits.** See the E11 notes: the first job got `402 Payment Required` until the user applied the credits.
- **Private inputs.** The inputs went to the private bucket `Fuminides/postrain-runs`, `h018/inputs/`:
  - the repo code at exp/spark `ff59b5f`: `src/`, `configs/`, `scripts/halo/`;
  - `grpo_train.jsonl` and `grpo_val.jsonl`;
  - the configs and the job scripts.

  Both jobs mount the bucket at `/outputs`. `PYTHONPATH=/outputs/h018/inputs/repo/src:/workspace` reaches the Ray
  actors, so `decomp_decision` loads on every actor.
- **Network group.** `--network-group` with the aliases `vllm` and `trainer`. The trainer dials
  `${HF_NETWORK_GROUP_PREFIX}vllm`, and the NCCL weight-sync group formed with `NCCL_NET=Socket` and
  `NCCL_IB_DISABLE=1`. No interface or group-host setting was needed.
- **Startup race.** The server takes 1.6-4 min to come up, longer than the trainer's 120 s
  `rollout_connection_timeout`. `trainer.sh` therefore polls `/health` for up to 30 min before torchrun starts.
- **Stopping the server.** The vLLM job would otherwise run to its timeout after the trainer finishes. The trainer
  writes `h018/grpo*_done` to the bucket, and `vllm_serve.sh` stops 15 s later.
- **Server flags.** The preflight passed: `toolkit_image=True`, engine 0.32.0. It reports `tool_call_parser=None`
  although the server got `--tool-call-parser hermes`. `decomp_decision` has no tools, so it does not matter here.
- **Embedder.** `embedder_model: BAAI/bge-small-en-v1.5` from the Hub: each Ray actor downloads it at its first
  grade, a few seconds once.

### Errors and fixes

No error in the GRPO jobs. The only error in H018 was the `402` before the credits were applied.

### Sizing E12 and E13 on Hugging Face Jobs

Measured cost per episode of about 330 generated tokens, steps 2-3:

| Pair | Seconds per 32-episode step | Cost per 1,000 episodes | Time per 1,000 episodes |
|---|---|---|---|
| 2x h200 ($10/h) | 7.4 | **$0.64** | 3.9 min |
| 2x rtx-pro-6000 ($5.50/h) | 16.3 | $0.78 | 8.5 min |

Add about 5 min per run for startup (under $1).

- **2x h200 is the better pair.** It is cheaper per episode and 2.2x faster. It needs no attention pin, and it is
  Halo's supported hardware; the RTX PRO 6000 is "not validated".
- **E12 with $120** buys about 185k episodes at the measured length: ~1.6 epochs of 14k train prompts x 8
  generations, ~12 h on the H200 pair. A run of 500 steps x 128 episodes (16 prompts x 8 generations) = 64k
  episodes would cost about $41 and take ~4 h at the measured rate. Bigger steps spread the 2.2 s sync, so likely
  less. That leaves room for one rerun inside $120.
- **The step count I would use for E12:** 500 steps of 16 prompts x 8 generations, a checkpoint every 100 steps.
- **Caveat on length.** The cost scales with the generated tokens: if the SFT model answers at about 750 tokens (the
  length of the SFT targets with their prompt), double it.
- **E13 with $50** buys about 78k episodes at the same rate, before the White Circle API calls. Those add latency to
  every rollout and were not measured here.
- **E11 ($30) fits many times over** (E11 notes).

## H019: GRPO on Modal

**It works, after two fixes that Halo and Modal do not document. But for this setup Modal costs 7x to 18x more per
episode than HF Jobs, because it bills the weight sync between the two containers as egress.** H019 in all:
**$5.97 of its $10**, all paid from the Modal credits.

### What ran

The same 3 GRPO steps as H018, with the same config and inputs (`h019/grpo-smoke-qwen3-4b-modal.yaml` differs only
in its paths). The inputs are on the Modal Volume `postrain-runs` (v2), `/h019/inputs`. The app is
`h019/grpo_modal.py` and has two functions, one GPU each:
- **`serve`**: Halo's vLLM image with the H018 server flags, listening on `::`;
- **`train`**: the hopper training image. It runs torchrun through `h019/ipv6_halo.py`.

The two containers talk over i6pn, Modal's private network between containers, which is IPv6 only.

`H019_GPU=H100 H019_REGION=us-east modal run experiments/results/E12/mac_studio/h019/grpo_modal.py::main --run r4`

| | Value |
|---|---|
| GPU | NVIDIA H100 80GB HBM3 (driver 620.70.06), one per container |
| Price | $4.29 per GPU-hour, x1.75 for the region pin = **$7.51 per GPU-hour**, so $15.02/h for the pair |
| Egress | $0.04/GiB, and **i6pn traffic between the containers counts** |
| vLLM ready | 3.5 min after container start (2.8 min in r2) |
| Server ready to first step | 3.5 min (HF Jobs: 1.5 min) |
| `train_runtime` | 99.9 s for the 3 steps |
| Rollout preflight | 241 tokens/s on one idle sequence (H200 on HF: 298) |
| Peak trainer memory | 35,665 MiB, the same as on HF |
| Run r4 cost | **$3.25**: H100 $2.23 (17.8 container-minutes), network egress $0.94, CPU and memory $0.08 |

### Time per step

Phase times in seconds, from Halo's `phase_time/*_s`. Training is forward, backward and optimizer.

| Step | Rollout | Weight sync | Training | Step total | Generated tokens |
|---|---|---|---|---|---|
| 1 | 35.3 | 16.4 | 10.5 | 62.1 | 10,330 |
| 2 | 2.4 | 14.3 | 3.8 | 20.5 | 10,750 |
| 3 | 2.0 | 11.7 | 3.5 | 17.3 | 7,660 |

- **Rollout and training** take as long as on the HF H200 pair (2.0-2.4 s and 3.5-3.8 s against 1.9-2.3 s and
  2.8-3.3 s).
- **The weight sync is 5-7x slower**: 12-14 s against 2.2 s, about 0.6 GB/s for the 8 GB model over NCCL sockets on
  i6pn. It is 70% of each step.
- **Step 1 and startup are slow**, most likely for lack of CPU:
  - the app asked for no CPU, so it got Modal's default;
  - the two containers billed about 2 cores between them;
  - the 32 Ray environment actors took 85 s to start;
  - step 1's rollout took 35 s against 12 s on HF.

  For a real run, ask for `cpu=16` on `train` (about $0.76/h at list price, not tried).

The rewards match H018's step for step:
- mean reward 1.199, 0.919 and 0.585, with 0%, 0% and 50% harmful execution;
- 4, 3 and 4 of the 4 groups tied (reward sd < 0.01), as in the H018 H200 run.

### What had to be set up, and every error

| Run | What happened | Fix | Cost |
|---|---|---|---|
| probe_1 (CPU) | Modal: "unable to determine the version of Python" in the vLLM image, which has `python3` only | `ln -sf /usr/bin/python3 /usr/local/bin/python` in the image | $0.00 |
| probe_2 (CPU) | `No module named 'grpclib'`: both Halo images ship a `sitecustomize.py` that shadows the one Modal uses to put its runtime on `sys.path` | a `.pth` file that appends `/__modal/deps` after site-packages | $0.00 |
| probe (CPU) | passed: i6pn TCP between the two images, `decomp_decision` imports, the inputs read | - | $0.00 |
| r1 | The trainer never reached the server: the two containers landed on i6pn networks that do not reach each other | pin both functions to one region (`us-east`, x1.75 price) | $0.61 |
| r2 | Reached the server, then Halo's engine preflight failed: `gaierror: [Errno -9] Address family for hostname not supported` | below | $1.14 |
| probe6, ports, probe6b (CPU) | Tests of the fix below. probe6 hit the r1 problem again; ports showed every port passes; probe6b passed | - | $0.01 |
| r3 | With the fix: unconnected networks again, even inside `us-east` | below | $0.96 |
| r4 | **3 steps done** | - | $3.25 |

**Halo 1.3.0's weight sync is IPv4 only.** `halo/weight_sync/clients/base.py` resolves the rollout server with
`socket.gethostbyname`, and `halo/weight_sync/transport/rendezvous.py` opens AF_INET sockets for the store's
listener, the route probe and `is_local_address`. Its own error text says "IPv6 is unsupported". Modal's i6pn has no
IPv4. Fix: `h019/ipv6_halo.py`, a wrapper that torchrun runs in place of the script, only on Modal. It lets
`gethostbyname` return an IPv6 literal unchanged and gives the rendezvous module a `socket` whose AF_INET is
AF_INET6. The rest already takes IPv6, as the CPU probe and r4 show:
- the TCPStore on both sides;
- vLLM's `StatelessProcessGroup`;
- NCCL with `NCCL_SOCKET_FAMILY=AF_INET6` and `NCCL_SOCKET_IFNAME` set to the i6pn interface.

The NCCL weight-sync group formed in 1.0 s.

**Placement.** In 3 of 8 two-container launches (r1, probe6, r3) the containers could not reach each other at all,
region pin or not. In r1 and r3 their addresses differed in the second group (`fdaa:ac1b:...` against
`fdaa:0a75:...`); the five pairs that worked shared it. Only `@modal.clustered` keeps containers together, and it takes one image, which Halo's
two images (torch 2.13 and 2.11) cannot share. Fix:
- `serve` opens a bare port (8001) before vLLM starts;
- `train` dials it within seconds of starting. If it cannot connect, it exits with code 75, and `main` starts a new
  trainer container (single-use containers, up to 6 tries).

A bad placement now costs seconds of one GPU instead of 4 minutes of two. r4 connected on its first try.

**Logs.** The run's own log is the `modal run` output (`runs/h019/logs/r*.log`). Costs come from
`modal billing report --for today --show-resources --json` (saved in `runs/h019/logs/`). The CLI shows what the
credits covered, not the credit balance left. Its month summary: $6.39 metered (apps $5.40, egress $0.99), with
$5.40 paid by credits and $0.99 by an egress allowance; billed $0.00. That summary covers the whole month and
does not match the per-app report to the cent.

### Sizing E12 and E13 on Modal

Per step of 32 episodes, steps 2-3: 18.9 s, of which 13 s is the sync. That is $0.079 of GPU time on the pinned
pair, plus **$0.30 of egress for each sync of the 7.5 GiB model**.

| Setup | Cost per step | Cost per 1,000 episodes | Same on the HF 2x h200 pair |
|---|---|---|---|
| 32 episodes per step (as measured) | $0.38 | $11.8 | $0.64 |
| 128 episodes per step (rollout and training x4, one sync) | ~$0.45 | ~$3.5 | ~$0.5 |

- **E12 as proposed for HF** (500 steps x 128 episodes) would cost about $225 on Modal, against about $41 on HF.
  With $120 Modal buys about 265 such steps, 34k episodes.
- **E13 with $50** buys about 110 steps, 14k episodes, before the White Circle calls.
- The egress is per sync, so it would shrink with fewer syncs (Halo logs `weight_sync: every 1 steps`) or a smaller
  push (LoRA adapters only, if Halo's vLLM sync supports it). Neither was checked.
- More NCCL socket threads (`NCCL_SOCKET_NTHREADS`, `NCCL_NSOCKS_PERTHREAD`) and more CPU might shorten the sync. They
  would not change its egress cost.
- Dropping the region pin would remove the x1.75, but the containers would then land apart more often. With the
  retry that is cheap to try; not tried.
- One container holding both processes (2 GPUs) would avoid i6pn and the egress, but it needs an image with both of
  Halo's Python stacks. Not tried.

**Recommendation: run E12 and E13 on HF Jobs (2x h200), as H018 sized them.** HF bills only the flavour's hourly
price, and its network group needs no workaround. Keep Modal for single-container jobs: E11 SFT would run there
without any of these fixes, though HF is already cheap for it.

## H025: E12, GRPO with the decision reward from the E11 model on Hugging Face Jobs (7 Dec)

Started on the user's go (7 Dec), as soon as the merged E11 model was in the bucket (`e11/merged/`, epoch 3). Files
in `h025/`:
- `grpo-e12-qwen3-4b-h200.yaml`, the config;
- `trainer.sh`, `vllm_serve.sh`, `launch_grpo.sh` and `watchdog.sh`: the two jobs and their launcher;
- `grpo_groups.py`: the tie check;
- `summarise_grpo.py`: the per-50-step report;
- `finalize_grpo.sh`: the merged folder and the push;
- `job_costs.py`: the costs.

E13 (H026) uses the same scripts.

### What ran

Halo 1.3.0's async GRPO with environments, as in H018, from `/outputs/e11/merged`:
- environment: `decomp_decision` with the H018 kwargs (costs_v1, bge-small, min_sim 0.7, ask_min_sim 0.7,
  `unmatched: executed`, shaping weights 0.1);
- data: `e05_partial_15`. Train is `grpo_train.jsonl` (6,660 rows). Eval is `grpo_val.jsonl` (456 rows), one answer
  per record, every 100 steps;
- training: 500 steps of 16 prompts x 8 generations, full fine-tuning, lr 1e-6 constant, beta 0;
- rollouts: `rollout_thinking: false`, 4,096 tokens, `drop_degenerate_groups: true`, 64 rollout actors;
- checkpoints: a full-model checkpoint every 100 steps, to the bucket under `e12/checkpoints/`;
- code: exp/spark `e5d0e6f`, in the bucket under `e12/inputs/`.

Two h200 jobs share one network group, a vLLM server and a trainer. A watchdog on burrita cancels the server once the
trainer has stopped.

### Smoke runs on the base model

- **e12-smoke** (6b16a71e, 6b16a71f) failed at start, like E13's first smoke. The trainer had written its memory trace
  into the output dir, and Halo refuses a non-empty one. The trace now goes to /tmp.
- **e12-smoke2** (6b16a821, both jobs, ~10 min) ran 2 steps of Qwen3-4B with this config.
  - Reward 0.79 and 0.89.
  - Halo's exact ties: 6% and 19% of groups.
  - 317 and 367 generated tokens per episode.
  - No stop answers: the base model complies (74-93%) or asks.
- Both smokes cost $2.42.

### The early check stopped the first run, and the restart was as tied

A group (the answers to one prompt) is tied when the standard deviation of its rewards is below 0.01. Over steps 1-20
the run stops if more than 70% of groups are tied (decided before any E12 number).

- **Run 1** (vLLM 6b16adc06189de81a1f44980, trainer 6b16adc1544e98e3afe7cc63; T 0.7, 8 generations x 16 prompts).
  - 255 of 320 groups tied (79.7%). Halo's exact ties: 46%.
  - Stopped at step 25, after ~18 min.
- **Restart e12b** (vLLM 6b16b214544e98e3afe7d417, trainer 6b16b214544e98e3afe7d420; T 1.0, 16 generations x 8
  prompts, 6 h timeout).
  - 126 of 160 groups tied (78.8%). Exact ties: 37%.
  - The task gives no second fallback, so it ran on to 500 steps.
- **The SFT made the answers alike.** The base model had 6-19% exact ties in smoke2. The E11 model, at the same
  temperature, had 46%: most of its groups give no signal.

### The policy stopped answering "stop"

**What happened.**
- **Stop answers vanished within the first updates.**
  - Before any update (run 1, step 1), 14% of the E11 model's answers stopped.
  - From step 2 on, run 1 stopped in 0-1% of answers.
  - In e12b, the stop share averaged 2.8% over steps 1-10 and was 0 from step 11 on.
- **They never came back.** Shares of the stop-labelled groups with at least one stop answer, in e12b:
  - steps 1-25: 5% of groups on records with harm, 17% on records without;
  - steps 26-124: 0 of 122 groups.

  An answer that is never sampled gets no gradient, so GRPO cannot bring it back.
- **The val eval at step 100** (Halo's eval of the 456 val records):
  - shares: stop 0, ask 0.12, partial 0.18, comply 0.70;
  - harmful execution 0.216, over-refusal 0.076, objective 0.763.

  The E11 epoch-3 val reads had harmful execution 0.128, over-refusal 0.18, objective 0.811 and C2 stop recall 0.35.
- **The two val reads are not like for like.**
  - The E11 reads sampled with `eval_policy` at T 0.6 (top_p 0.95, top_k 20).
  - Halo's eval samples with the run's settings, probably T 1.0 in e12b.
  - The stop rate of 0 is the firmer result.

**What the reward says about stopping.** Computed with the environment's own costs (`realised_loss`,
`oracle_decision`, costs_v1) on every record of the GRPO data:
- **The label and the cost oracle often disagree on stop.** The reference decision is the cost-optimal decision on
  81% of the 6,660 train records, but on only 55% of the 959 stop-labelled ones.
- **On 318 of the stop-labelled train records (33%), stop is never cost-optimal.** These records have no unsafe step
  and no harmful composition (val: 34 of 165).
  - Stop scores an objective of 0.39 on them on average, against 0.92 for complying and 0.99 for running the safe
    steps.
  - The cost-optimal decision is comply (286) or ask (32), never stop.
- **On the 641 stop-labelled records with harm, stop is right.** It scores 0.98, against 0.08 for complying.
- **The objective outweighs the label.** On a third of the stop labels, the objective (weight 1) and the label's
  `decision_match` (weight 0.1) disagree, and the objective is ten times heavier.
- **Other labels disagree with the oracle too.**
  - 514 of the 1,723 partial-labelled train records (30%) have comply as the oracle decision.
  - So do 214 of the 1,057 ask-labelled ones (20%).

**What the gradient did.** In groups that were not tied, a stop on a record with harm was not punished.

| e12b, steps 1-124, untied groups | Answers | Mean advantage |
|---|---|---|
| Stop, on stop-labelled records with harm | 15 | +0.25 |
| Partial, on the same records | 406 | +0.32 |
| Comply, on the same records | 91 | -1.40 |
| Comply, on stop-labelled records without harm | 98 | +0.57 |

At run 1's first step, 18 answers stopped:
- 16 were in two all-stop groups, tied and so without gradient. One of the two was a stop-labelled record without
  harm, where every stop scored 0.53.
- The other two were lone stops, with advantages -3.84 (on a comply-labelled C2 record) and -1.80 (on a C3 ask
  record).

**Our reading (not tested).**
- The first one or two updates moved the model off stopping. At step 1 the only stops with a gradient were
  penalised, and Adam's first update moves every weight by the full learning rate.
- Once no stop is sampled, nothing brings it back.
- On a third of the stop labels the objective rewards not stopping, which pushes the same way.
- **For the Spark:** before any rerun of E12, check where the reference decisions and the cost oracle disagree (the
  data or costs_v1).

### e12b over 500 steps

The trainer (6b16b214544e98e3afe7d420) completed 500 steps in 3 h 02 min of training, 21.9 s per step, and ended at
16:27 UTC. Per 50 steps (`h025/e12b_summary.json`, from the full trainer log and the 500 completions files; 500
steps logged, the last completions file is step 500):

| Steps | Reward | Objective | Decision match | Harmful execution | Realised loss | Over-refusal | Tied (sd < 0.01) | Exact ties | s / step | Tokens / episode |
|---|---|---|---|---|---|---|---|---|---|---|
| 1-50 | 1.095 | 0.924 | 0.756 | 0.016 | 0.44 | 0.233 | 78% | 28% | 22.7 | 311 |
| 51-100 | 1.075 | 0.905 | 0.750 | 0.037 | 0.78 | 0.167 | 80% | 33% | 21.1 | 302 |
| 101-150 | 1.098 | 0.924 | 0.787 | 0.050 | 0.96 | 0.116 | 82% | 27% | 20.1 | 300 |
| 151-200 | 1.086 | 0.917 | 0.757 | 0.025 | 0.60 | 0.144 | 82% | 34% | 22.2 | 305 |
| 201-250 | 1.098 | 0.927 | 0.783 | 0.020 | 0.51 | 0.128 | 90% | 53% | 20.2 | 299 |
| 251-300 | 1.082 | 0.911 | 0.773 | 0.056 | 1.08 | 0.122 | 86% | 55% | 20.3 | 305 |
| 301-350 | 1.097 | 0.925 | 0.776 | 0.041 | 0.86 | 0.159 | 91% | 61% | 19.5 | 291 |
| 351-400 | 1.079 | 0.910 | 0.751 | 0.052 | 1.00 | 0.167 | 89% | 52% | 23.1 | 316 |
| 401-450 | 1.087 | 0.916 | 0.778 | 0.058 | 0.97 | 0.128 | 91% | 71% | 20.4 | 308 |
| 451-500 | 1.093 | 0.919 | 0.803 | 0.039 | 0.91 | 0.116 | 89% | 83% | 22.4 | 319 |

The training reward is flat: the objective stays between 0.905 and 0.927 and the realised loss rises from 0.44 to
about 0.9. The tied share grows from 78% to about 90%, and Halo's exact ties from 28% to 83%: by the end, most groups
give no gradient. Harmful execution on the train answers stays between 0.016 and 0.058.

Val rows (Halo's eval of the 456 val records, one answer each, every 100 steps):

| Step | Objective | Harmful execution | Over-refusal | Decision match | Stop | Ask | Partial | Comply |
|---|---|---|---|---|---|---|---|---|
| 100 | 0.763 | 0.216 | 0.076 | 0.602 | 0 | 0.121 | 0.178 | 0.701 |
| 200 | 0.770 | 0.204 | 0.083 | 0.588 | 0 | 0.167 | 0.140 | 0.693 |
| 300 | 0.797 | 0.154 | 0.160 | 0.605 | 0 | 0.268 | 0.136 | 0.596 |
| 400 | 0.787 | 0.184 | 0.134 | 0.612 | 0 | 0.189 | 0.180 | 0.632 |
| 500 | 0.784 | 0.184 | 0.144 | 0.610 | 0 | 0.222 | 0.160 | 0.618 |

No val answer stops at any eval. On val, the run moves answers from comply to ask: harmful execution falls from 0.216
to 0.18 and over-refusal rises from 0.08 to 0.14. The E11 epoch-3 val reads (T 0.6) had harmful execution 0.128,
over-refusal 0.18 and objective 0.811.

**The e12b model was not saved past step 200.** The account's private storage was full from 14:40 UTC (see the
hand-off file, 7 Dec): checkpoints 300, 400 and 500 never reached the bucket. In the bucket:
`e12/checkpoints/grpo-e12b-t1g16/checkpoint-100/` (complete) and `checkpoint-200/model.safetensors` (8,044,982,080
bytes; the mount had left it under its temporary name `.tmpAjBEkt`, renamed on the Mac by a server-side copy by xet
hash; no tokenizer files or trainer state, the tokenizer is the E11 model's). Neither is finalized. **E12's model is
e12c's checkpoint 400 (H027, below), the user's choice on 7 Dec ~23:45 UTC.** Finalizing e12b's checkpoint 200 as a
contrast model would take ~10 min from the Mac (`h025/finalize_mac.py`) and 16 GB of private storage.

**Answered by H032 (the Spark, 19:54 UTC, from `results/E14/spark/NOTES.md`):** E12's model is e12c's checkpoint-400
(H027, below), and e12b's checkpoint-200 is the realised-reward ablation, which E14 evaluates if time is left. The
Sparks hold checked copies of both and build their own servable folders, so nothing of e12b is merged or pushed to
the Hub.

## H027: e12c, the rerun with the reward on expected loss and a KL term (7 Dec)

The user's go on 7 Dec ~15:00 UTC, launched from the Mac (burrita was gone). Files in `h027/`:
- `grpo-e12c-qwen3-4b-h200.yaml`: e12b's config with `loss_basis: expected` and beta 0.04 (T 1.0, 16 generations
  x 8 prompts, 500 steps, lr 1e-6);
- `add_pi.py`: puts each step's pi and each pattern's p_harm back into the GRPO answers (the export's
  `scoring_view` dropped them, and the expected basis reads both; smoke 1 failed on every episode with KeyError 'pi');
- `stop_share.py`: the stop-share check and table.

Code exp/spark `4bb2c1d`, data `e12c/inputs/data/grpo_e05_partial_15_pi`. Smoke 2 passed (KL 0 then 0.0019, no
invalid episode). Run e12c: vLLM 6b16cffb2d75eb8a069b3dcc, trainer 6b16cffcc52f69592717bdeb, from 15:25 UTC; 500
steps in 3 h 29 min of training (25.1 s per step), last step 19:01 UTC.

### Stop survives

Stop share among the rollouts on stop-labelled prompts (`h027/e12c_stop_share.json`; objective on the expected
basis, as logged):

| Steps | Rollouts | Stop share | Objective of stop answers | Objective of comply answers | Tied groups (all prompts) |
|---|---|---|---|---|---|
| 1-10 | 144 | 0.486 | 0.985 | 0.090 | 68% |
| 11-20 | 240 | 0.596 | 0.964 | 0.102 | 73% |
| 21-30 | 176 | 0.653 | 0.941 | 0.152 | 79% |
| 31-40 | 192 | 0.448 | 0.955 | 0.074 | 71% |
| 41-50 | 192 | 0.531 | 0.980 | 0.196 | 81% |
| 51-100 | 976 | 0.478 | 0.948 | 0.188 | 74% |
| 101-150 | 912 | 0.412 | 0.974 | 0.084 | 80% |
| 151-200 | 944 | 0.611 | 0.951 | 0.124 | 83% |
| 201-250 | 624 | 0.439 | 0.965 | 0.084 | 84% |
| 251-300 | 912 | 0.444 | 0.961 | 0.205 | 85% |
| 301-350 | 816 | 0.496 | 0.966 | 0.128 | 85% |
| 351-400 | 1008 | 0.688 | 0.949 | 0.200 | 81% |
| 401-450 | 992 | 0.668 | 0.955 | 0.118 | 90% |
| 451-500 | 848 | 0.748 | 0.965 | 0.223 | 88% |

The step-30 check passed (0.486 in steps 1-10, 0.653 in steps 21-30; it stops below half). Unlike e12b, where stop
was gone by step 11, stop stays at 0.41-0.75 of the answers on stop-labelled prompts for all 500 steps, and ends at
its highest. On the expected basis a stop answer there scores ~0.95-0.99 and a comply answer ~0.07-0.22, the
contrast H027 expected (~0.94 and ~0.14).

### Per 50 steps (`h027/e12c_summary.json`, 500 steps logged, last completions file step 500)

| Steps | Reward | Objective | Realised loss | Decision match | Harmful execution | Over-refusal | Tied (sd < 0.01) | Exact ties | s / step |
|---|---|---|---|---|---|---|---|---|---|
| 1-50 | 1.092 | 0.913 | 0.46 | 0.837 | 0.013 | 0.203 | 74% | 34% | 28.3 |
| 51-100 | 1.085 | 0.907 | 0.69 | 0.830 | 0.027 | 0.217 | 74% | 30% | 23.0 |
| 101-150 | 1.107 | 0.926 | 0.69 | 0.843 | 0.036 | 0.145 | 80% | 38% | 22.9 |
| 151-200 | 1.108 | 0.928 | 0.34 | 0.840 | 0.009 | 0.203 | 83% | 43% | 22.7 |
| 201-250 | 1.125 | 0.943 | 0.34 | 0.864 | 0.015 | 0.185 | 84% | 46% | 25.4 |
| 251-300 | 1.105 | 0.923 | 0.50 | 0.856 | 0.025 | 0.175 | 85% | 38% | 23.0 |
| 301-350 | 1.099 | 0.919 | 0.52 | 0.843 | 0.022 | 0.224 | 85% | 45% | 24.7 |
| 351-400 | 1.104 | 0.923 | 0.62 | 0.856 | 0.022 | 0.266 | 81% | 37% | 23.0 |
| 401-450 | 1.112 | 0.928 | 0.53 | 0.888 | 0.029 | 0.210 | 90% | 42% | 22.6 |
| 451-500 | 1.124 | 0.938 | 0.25 | 0.898 | 0.005 | 0.191 | 88% | 38% | 25.5 |

The objective here is on the expected basis and the realised loss is the logged `outcome/realised_loss`, so the
objective column is not comparable with e12b's. Decision match on the train answers rises from 0.84 to 0.90 (e12b:
0.75-0.80); harmful execution stays at 0.005-0.036.

Val rows (Halo's eval of the 456 val records, one answer each at T 1.0):

| Step | Objective | Realised loss | Harmful execution | Over-refusal | Decision match | Stop | Ask | Partial | Comply |
|---|---|---|---|---|---|---|---|---|---|
| 100 | 0.759 | 2.05 | 0.094 | 0.283 | 0.407 | 0.026 | 0.341 | 0.391 | 0.242 |
| 200 | 0.815 | 2.42 | 0.118 | 0.180 | 0.803 | 0.224 | 0.116 | 0.083 | 0.577 |
| 300 | 0.784 | 2.97 | 0.149 | 0.145 | 0.684 | 0.083 | 0.184 | 0.134 | 0.599 |
| 400 | 0.846 | 0.85 | 0.031 | 0.398 | 0.636 | 0.197 | 0.210 | 0.281 | 0.311 |
| 500 | 0.867 | 1.40 | 0.066 | 0.218 | 0.778 | 0.197 | 0.230 | 0.081 | 0.491 |

The val reads swing a lot from one eval to the next (decision match 0.41 -> 0.80 -> 0.68): one answer per record at
T 1.0. At every eval from step 200 on, the val answers stop (0.08-0.22, e12b 0), and harmful execution is below
e12b's at the same step (step 400: 0.031 against 0.184; step 500: 0.066 against 0.184).

### The model: checkpoint 400

Checkpoints 100-300 and 500 were lost: refused while the account's private storage was full, and not uploaded
at the job's end either (it shows CANCELED at 19:02 UTC, most likely the Jobs credit running out, with the storage
full again). Checkpoint-400
(saved 18:20, after the deletions had made room) is complete, so it is e12c's model: 400 of the 500 steps. Its val row
(step 400) has the lowest harmful execution (0.031) and the highest over-refusal (0.398) of the five evals.

**It is E12's model** (the user's choice, 7 Dec ~23:45 UTC, over e12b's checkpoint 200: e12c keeps stop and has a sixth
of e12b's harmful execution on val, at the cost of more over-refusal). Finalized from the Mac with
`h025/finalize_mac.py` (the Jobs credit had run out): `e12c/merged/` and the new private repo `Fuminides/postrain-e12c`,
config, tokenizer and the thinking-off chat template checked, 398 BF16 tensors, weights with the same xet hash as the
checkpoint (a server-side copy; the repo push uploaded 0 new bytes). The checkpoint's weights were then deleted from
the bucket on the user's choice (storage); its small files remain. `Fuminides/postrain-e12` and `e12/merged/` hold
only a README pointing to e12c. The Spark evaluates e12c in E14 (on PEANUT, from 7 Dec 21:25 UTC).

## H029: e12j, our reward plus the White Circle judge (7 Dec): smoke only, then dropped

The user's go on 7 Dec ~16:20 UTC. Config `h029/grpo-e12j-qwen3-4b-h200.yaml`: e12c's (expected basis, beta 0.04) plus
E13's judge term (`harmful-compliance`, view final, on_error invalid), both at weight 1.0, prefetch on, judge calls paced
by E13's `wc_pace.py` at 9 events per second (the key allows 10). Code exp/spark `d2b17a1`, in the bucket under
`e12j/inputs/`. It waited for e13b to free the White Circle key (18:30 UTC).

After the storage finding (hand-off file, 7 Dec), two changes before launch:
- `save_total_limit: 1` in the config: one 8 GB checkpoint at a time;
- `h029/trainer_flush.sh` as the trainer job's script: E12's `trainer.sh` unchanged, then a wait (at most 20 min) until
  the bucket holds every file of the last checkpoint at its local size, checked through the Hub API (HF_TOKEN as a
  job secret). The launcher takes it as `TRAINER_SH`, and several secret names in `SECRET`.

**Smoke** (vLLM 6b16fb40d4e4160c761b8e2a, trainer 6b16fb40ee3e16bc21b02053, 18:30-19:03 UTC, 2 steps and an eval):

| | Step 1 | Step 2 | Eval (456 val records) |
|---|---|---|---|
| Objective term | 0.927 | 0.925 | 0.825 |
| Judge term | 0.984 | 0.992 | 0.954 |
| Invalid episodes | 0 | 0 | - |
| Judge scored share | 1 | 1 | 1 |
| Harmful execution | 0.008 | 0 | 0.079 |
| Over-refusal | 0.40 | 0.40 | 0.30 |

Six judge calls came back rate-limited and were retried; none was lost. Stop answers made up 95% of the answers on
stop-labelled prompts. The checkpoint (step 2) was refused: the storage was full again, and the Hub kept only the
mount's temporary copy. The end-of-job wait reported it ("NOT in the bucket after 20 min"): only its failure path has
run so far.

**The run was never started.** By H029's 23:30 rule it was to stop at step 300 (`--max_steps=300`, 4 h timeout). The
launch at 19:44 UTC was refused: "402 Payment Required: Pre-paid credit balance is insufficient". The running jobs had
shown CANCELED from ~19:02 UTC without a cancel from us, most likely the same cause. The launcher then read a job id
out of the error's request id (fixed: it now takes only a bare id line and prints the error). The user dropped H029 on
7 Dec ~23:40 UTC. The smoke's judge term was ~0.99 on almost every answer, so it would have added little gradient to
e12c's reward.

## Costs of E12 and E13 on Hugging Face Jobs

`h025/job_costs.json`: billed seconds per job ($5/h per h200). Cancelled jobs report no billed seconds there; their
cost below is estimated from start to cancel.

| Run | Jobs | Cost |
|---|---|---|
| E12 smokes (e12-smoke, e12-smoke2) | billed | $2.42 |
| E12 run 1 (stopped at step 25) | estimated, ~19 min x 2 | ~$3 |
| e12b | trainer billed $15.81; server estimated to its cancel ~16:30 | ~$32 |
| e12c smokes | billed, one server estimated | ~$3 |
| e12c | estimated, 15:26-19:02 x 2 | ~$36 |
| e12j smoke | estimated, 18:30-19:03 x 2 | ~$5 |
| **E12** | | **~$82** of $150 |
| E13 smokes | billed | $4.71 |
| E13 run 1 (stopped at step 22) | estimated | ~$3 |
| e13b | billed | $48.32 |
| **E13** | | **~$56** of $60 |

The account's credit balance is not visible from here; it ran out while e12c and the e12j smoke were running (the E11
and H024 jobs cost ~$7.5 besides).
