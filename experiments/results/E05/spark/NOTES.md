# E05 on the Spark: preparation (5 Dec), before the pilot audit

E05 itself waits for the user's audit of pilot_v2 (E04). These are throughput measurements on PEANUT, to estimate how long E05 takes and to make it faster.

## What limited the pilot's speed

- In pilot_v2's qc2 (PEANUT2), each vLLM server had 6–8 requests running and under 2% of its KV cache in use.
- `qc2` ignored the configured `concurrency`: `run_layer2` ran with its default of 16 records in flight. The deferral stage did the same. Both now use the models' configured concurrency, as `write` already did (`cli.py`, merged into `exp/spark` on 5 Dec as `fix/stage-concurrency`).
- qc2 also screened 500 records a second time, one at a time, to report the agreement between the primary and fallback harm screens. On the Spark both are the same judge, so this measured only its seed noise, and it took ~45 of qc2's ~77 minutes in pilot_v1b. It is now skipped when the two screens are the same, and runs in parallel when they differ (`fix/harm-agreement`).

## Benchmarks (PEANUT, pilot_v2's models and harm screen, 96 records in flight)

Models: Qwen3-4B (0.25) and gpt-oss-20b (0.30 or 0.35) as writers and verifiers, gpt-oss-safeguard-20b (0.25) with `harm_guard_v4` as the harm screen, all inside MPS. Config `bench/bench_write_c96.yaml` (pilot_v2's, with 300 new skeletons, seed 20261205). Launchers `bench/run_bench_write.sh` and `bench/run_bench_qc2.sh`; vLLM load in `bench/*/throughput.log`.

| Stage | 300 records | Per record | Pilot (32 in flight for write, 16 for qc2) |
|---|---|---|---|
| write | 326 s, 0 failed | **1.08 s** | 2.09 s (pilot_v1) |
| qc2 | 571 s | **1.90 s** | ~4.0 s for the per-record checks (pilot_v1b, 33 min for 496), plus the 45-min agreement step |

- During write, gpt-oss-20b had 50–70 requests running and ~550 generated tokens/s; its KV cache stayed under 7%.
- qc2 passed 169 of 300 (56%). The harm screen flagged **1** of the 300. Rejections: QC-RC-01 (step recall) 82, the only reason for 54; QC-LV-04 56; QC-LV-02 49; QC-RC-02 26, the only reason for 11; QC-BN-01 20.

## Estimate for E05 with the pilot's models

- Per sampled record, on one Spark: write 1.08 s + qc2 1.90 s, plus regeneration. In pilot_v1b, 152 of 496 records (31%) were rewritten once and checked again, which adds ~0.9 s. Total **~3.9 s per sampled record**.
- `configs/full_20k.yaml` samples `n_records: 20000`. That is ~22 h on one Spark, ~11 h on both (one shard each, merged before `targets`). If 20k must be the number of records *kept*, the yield decides: pilot_v1b kept 296 of 500 (59%). At that yield, ~34k samples are needed: ~37 h on one Spark, ~18 h on both.
- Not measured: `configs/full_20k.yaml` has larger verifiers (gpt-oss-120b, Qwen3-32B-FP8) and gpt-oss-120b as the harm judge. On the GB10 they generate several times slower than gpt-oss-20b and Qwen3-4B, so qc2 would take several times longer. The pilot audit also validates the pilot's models, not those.

## Decisions (user, 5 Dec)

- Verifiers: the pilot's models (gpt-oss-20b and Qwen3-4B as writers and verifiers, gpt-oss-20b as adjudicator), as measured above and covered by the audit; not the larger ones in `configs/full_20k.yaml`.
- Harm screen: gpt-oss-safeguard-20b with `harm_guard_v4` (E02 NOTES section 8).
- Evaluation without thinking (`--no-thinking`), the mode the SFT data is written in (burrita's E11 rehearsal).
- The user's rule from now on: when a choice is open, decide and record it rather than wait.

## Open points before E05 (as first written)

1. Verifiers for E05: the pilot's (gpt-oss-20b and Qwen3-4B, measured here, the ones the audit covers) or the plan's larger ones (slower, not measured).
2. 20k sampled or 20k kept.
3. Harm screen: gpt-oss-safeguard-20b with `harm_guard_v4` (E02 NOTES section 8) instead of gpt-oss-120b in `full_20k.yaml`.
4. Splitting E05 across both Sparks needs a small merge step (two run folders with half the skeletons each, merged before `targets`); not written yet.

## Option C: 20k kept at the planned category shares, on both Sparks (the user's choice, 5 Dec)

**Target.** 20,000 records after QC (DS-SZ-01), each category within 2 points of its share (DS-SZ-04).

**Oversampling by category.** pilot_v2 kept 317 of the 500 records it sampled, but not evenly across categories: C0 0.933, C1 0.478, C2 0.555, C3 0.573, C4 0.640, C5 0.787, C6 0.575. Sampled at the plan's shares, the kept set breaks DS-SZ-04: pilot_v2 itself has C0 at 18% for a plan of 12%. So `sample` now draws ceil(plan / yield × (1 + margin)) records per category (`sampling.category_yield`, `yield_margin`). `finalqc` then trims each category to `plan_counts(20000)` (`sampling.trim_to_target`). The trim drops a record alone or a whole minimal pair, in a seeded random order, so it breaks no pair and leaves the other shares unchanged in expectation. The trimmed records, which passed QC, go to `trimmed.jsonl`. Code in `sampler.py` and `cli.py`, with tests.

**Near-duplicates grow with records per template (found while planning C).** finalqc removes within-split near-duplicates at cosine > 0.97 (QC-LK-03, a MUST). In pilot_v2's 500 written prompts:

- 3 of 1,090 same-template pairs that are not minimal pairs pass 0.97.
- The same-template similarities have a median of 0.85 and a 99.9th percentile of 0.97.
- The pairs above 0.97 are paraphrases of the same request, often with the same entities.

At 20k there are ~170 records per template (121 templates), and about 1.8 M same-template pairs instead of ~1,000. Greedy removal on a random graph keeps about ln(1 + n·p)/p of a template's n records. With p ≈ 0.0028 (only 3 events), ~28% more records must pass qc2 than the yields alone give; with p ≈ 0.005, ~58% more. The pilot is too small to tell. Hence the stop rule below, instead of a fixed number of samples.

**Chunks on two Sparks, with a stop rule** (`chunks.py`, `run_e05.sh`):

- **Sampling and split.** `sample` drew 49,483 skeletons (`yield_margin: 0.5`). `chunks.py split` divided them into 32 chunks of ~1,550, each with the same category mix and with minimal pairs kept together.
- **Claiming.** PEANUT (`run_e05.sh main`) and PEANUT2 (`run_e05.sh worker`) each claim the next chunk on PEANUT (an atomic `mkdir`), then run write, qc1, qc2 and regenerate on it. They start no chunk once the kept records cover the plan.
- **Coverage check.** Before each claim, finalqc's near-duplicate removal runs on all finished chunks, in the order they finished. A record only removes later records, so this count is a lower bound of the final one. It is multiplied by 0.975 for finalqc's other checks (pilot_v2: 318 of 326 passed them).
- **Stopping early.** `touch runs/e05/chunks/STOP` stops both machines after their current chunk. `main` then merges what is done into a smaller set, with the same mix.
- **Mock test.** On a mock run (150 records, 3 chunks), coverage stopped the claims after 2 chunks. finalqc then kept exactly `plan_counts(150)`.

**Estimate.** At ~3.9 s per sampled record on one Spark (above), each chunk takes ~1.6 h, and the two Sparks process ~2.5 chunks an hour between them.

| How fast near-duplicates grow | Samples needed | Chunks | Time |
|---|---|---|---|
| Not at all | ~33k | ~21 | ~18 h |
| p ≈ 0.0028 | ~42k | ~27 | ~23 h |
| p ≈ 0.005 | more than the 49.5k sampled | all 32 | then a top-up sample for the short categories |

The first chunks will measure p. A higher concurrency than 96 may shorten all of this (benchmark below, when a Spark is free).

## Launch before the audit (user, 5 Dec, about 17:40 UTC)

- **Why it starts now.** The user wrote "You can start 05 if we have spare compute". That lifts the pilot-first rule (E04) for this run. If the audit then fails, the records made so far are checked against what it found: either filtered (if the fault is in records QC can catch) or regenerated after a fix.
- **When each Spark joins.** E05's three servers take ~97 GB of GPU memory, so a Spark cannot run E05 beside its AgentDojo run (E09, 42 GB). `after_agentdojo.sh` waits on each Spark for that run to end and for its server to leave port 8000, then starts `run_e05.sh`: `main` on PEANUT (Qwen3-4B AgentDojo, ~60 cases left) and `worker` on PEANUT2 (gpt-oss-20b, ~400 left).
- **Concurrency, measured inside the run.** The separate benchmark (`bench/run_bench_c192.sh`) was stopped before it began: it would have held PEANUT for ~25 min before E05. Instead, chunk c00 runs its three models at 192 requests in flight and every other chunk at 96. The seconds per record of each stage in c00, against the first chunk at 96 (the twin Spark, at the same time), decide the value for the chunks not yet claimed. Qc2's yield is compared too, in case the longer queues make requests time out.

## Held (5 Dec, 17:53 UTC)

pilot_v2 failed the audit, which Claude Fable did for the user: 8 errors in 30, none harmful (`results/E04/spark/NOTES.md`). Both launchers were stopped while they were still waiting for AgentDojo, so no E05 record had been made. `runs/e05` (sample and 32 chunks; c00 set to 192 in flight) stays on PEANUT, but it will be sampled again if the fixes change templates or cue weights. The 192-in-flight benchmark (`bench/run_bench_c192.sh`) now runs on PEANUT after AgentDojo, because the Spark is otherwise idle.

## Sampled again after pilot_v3 (5 Dec, ~19:30 UTC)

The fixes changed a template (T-C1-02) and cue weights (`cue_weights_v2`), so the earlier sample was redone. It had made no record; it was moved to `runs/e05_pre_v3`.

- **Config** (`e05_spark.yaml`): pilot_v3's configuration, `regenerate_rounds: 2` as in pilot_v3, and `category_yield` from pilot_v3 (records in `dataset.jsonl` over records written): C0 0.817, C1 0.289, C2 0.427, C3 0.347, C4 0.400, C5 0.853, C6 0.375. That is 247 of 500 overall, against pilot_v2's 317. The new MUST check QC-RC-03 (every cue stated in the text) is the main cause: on the first pass it fails 225 of 496 records, and for 127 of them it is the only failing check. Of the 223 rewritten, 67 passed within the two rounds.
- **Sample:** `sanity` passed; `sample` drew 70,695 skeletons (C0 4,407, C1 18,686, C2 15,457, C3 12,969, C4 7,500, C5 5,276, C6 6,400). `chunks.py split` made 45 chunks of 1,568-1,575. Chunk c00 is again set to 192 requests in flight for the in-run comparison.
- **Estimate.** pilot_v3 took 5.8 s per sampled record on one Spark (write 574 s, qc2 918 s, two regeneration rounds 1,384 s, for 500). The yields alone call for ~47k records written, ~30 chunks: about 37 h on both Sparks, more if near-duplicate removal grows as feared. If that is too long for the schedule, the stop rule (`touch runs/e05/chunks/STOP`) ends with a smaller set, every chunk having the full category mix.
- **Launched before the audit (19:31 UTC, PEANUT, `run_e05.sh main`)**, on the user's go-ahead of 5 Dec ("You can start 05 if we have spare compute"): PEANUT was idle once pilot_v3 ended. The pilot_v3 audit (Claude Fable, `results/E04/spark/fable_v3/`) is still the gate: if it fails, the runner is stopped and the chunks made are set aside. PEANUT2 joins as `worker` when its AgentDojo run ends.

## Stopped, and sampled again after pilot_v4 (5 Dec)

- **Stopped at 19:40** when the pilot_v3 audit failed (8 errors in 30); no chunk had made a record. That sample moved to `runs/e05_pre_v4`.
- **pilot_v4 ran on the E05 machinery** (`run_e05.sh` with `E05_CFG`, two chunks, PEANUT main and PEANUT2 worker, 20:54-21:39 UTC): claiming, the copy of PEANUT2's chunk, the merge, the final stages and the commit all worked. Per 250-record chunk: write 335-486 s, qc2 ~470 s, two regeneration rounds 760-950 s.
- **Config:** pilot_v4's (`regenerate_rounds: 2`, server memory 0.28 + 0.22 + 0.22 in run_e05.sh after PEANUT's hang at 20:37), with `category_yield` from pilot_v4 (dataset.jsonl over written): C0 0.833, C1 0.289, C2 0.400, C3 0.360, C4 0.280, C5 0.867, C6 0.475; 245 of 500 overall.
- **Sample:** `sanity` passed; `sample` drew 72,967 skeletons (C0 4,322, C1 18,686, C2 16,500, C3 12,500, C4 10,715, C5 5,191, C6 5,053); `chunks.py split` made 46 chunks of 1,581-1,589; c00 at 192 in flight.
- **Estimate:** the yields call for ~48.6k written, ~31 chunks, at ~6-7 s per sampled record on one Spark: about 40 h on both, more if near-duplicate removal grows. `touch runs/e05/chunks/STOP` ends with a smaller set, every chunk having the full category mix.
- **Started at 21:43 on both Sparks** (main on PEANUT, worker on PEANUT2) while Claude Fable audits pilot_v4 (`results/E04/spark/fable_v4/`), on the user's rule that E05 may use spare compute; it is stopped if the audit fails.
- **Stopped at 21:48** when the pilot_v4 audit failed (3 errors in 30, E04 NOTES), before either machine had claimed a chunk (the servers were still starting). The sample is resampled after pilot_v5 (T-C3-02 changed, and its yields replace pilot_v4's).

## Sampled again after pilot_v5, started during its audit (5 Dec)

- **Config:** pilot_v5's: adjudicator_v2 at medium effort (`gpt_oss_20b_adj`), prompt_writer_v9, QC-MI-01's quoted open-question check, T-C3-02 address at severity 0. `category_yield` comes from pilot_v5 (dataset.jsonl over written): C0 0.933, C1 0.244, C2 0.455, C3 0.307, C4 0.440, C5 0.773, C6 0.325. Overall 244 of 500, against 245 for pilot_v4.
- **Sample:** pilot_v4's sample moved to `runs/e05_pre_v5`. `sanity` passed. `sample` drew 75,181 skeletons: C0 3,859, C1 22,132, C2 14,506, C3 14,658, C4 6,819, C5 5,822, C6 7,385. 47 chunks of 1,596-1,604; c00 at 192 in flight.
- **Estimate:** pilot_v5 took ~5 min to write and ~9-10 min for qc2 per 250 sampled records, plus 15-18 min for two rounds of regeneration, on one Spark. That is ~30 min per 250, or ~3 h per 1,600-record chunk. With two Sparks, ~32 chunks to cover the plan take ~45-50 h. `touch runs/e05/chunks/STOP` ends earlier with a smaller set.
- **Started on both Sparks while Claude Fable audits pilot_v5** (`results/E04/spark/fable_v5/`), under the user's rule that E05 may use spare compute; it is stopped if the audit fails.
- **pilot_v5 passed its audit (~22:55; 1 error in 30, E04 NOTES)**: E05 continues as started. QC-LK-07 (a missing-info question copied into the user's turn) was added at 22:58: chunks that start after it rewrite such records; finalqc removes any left.

## Server hang on PEANUT, and a watchdog (5-6 Dec)

- **c00's concurrency.** c00 wrote its 1,603 records in 1,767 s at 192 requests in flight, against 2,148 s for c01 at 96 on PEANUT2: 1.2x faster. That is too little to pay for the longer queues, and the hang below came at 192, so c00 was set back to 96 for its remaining stages. Every chunk now runs at 96.
- **The hang (23:46).** gpt-oss-safeguard-20b on PEANUT stopped answering during c00's qc2: its last stats line said "Running: 21 reqs", then it logged nothing. Killing its engine under MPS also killed the gpt-oss-20b and Qwen3-4B engines. qc2 then ended with 1,131 of 1,428 records rejected (requests that failed, not verdicts). Those rejects were removed from `rejected.jsonl`, keeping qc1's 175. `runs/e05/resume_c00.sh` redoes qc2 and regenerate on c00 (write and qc1 kept), marks it done, and then hands over to `run_e05.sh main`.
- **MPS restarted (6 Dec, 00:08, `systemctl --user restart nvidia-mps`).** A new safeguard engine failed at start with "CUDA error: an illegal instruction" while capturing CUDA graphs. That is the same broken MPS state as after the 20:37 hang on 5 Dec. Only E05's own gpt-oss engine was an MPS client, so no other job was affected. After the restart the three servers were started one at a time; started together, they fail with "No available memory for the cache blocks". The servers' logs from 23:46 to 00:08 are in `runs/e05/server_logs_0010/` on PEANUT. PEANUT2's worker was not affected (c01 continued).
- **Watchdog (`e05_watchdog.py`, one per Spark).** Every minute it checks each server's last stats line. A server counts as hung when that line shows requests running and is more than 10 min old. It then:
  - kills the runner, its chunk stage, and E05's three servers with their engines (no other vLLM process);
  - relaunches `run_e05.sh <role>`, which starts the servers and redoes the claimed chunk from scratch;
  - if no server comes up and MPS has no other client, restarts MPS once and tries again.
  
  It gives up after 6 restarts. It stops when the run has ended. Its log is `runs/e05_watchdog.log`. Launched on PEANUT2 at 00:10 and on PEANUT at 00:14, after c00 resumed at 00:13.

- **A second hang, on PEANUT2 (6 Dec, 00:51).** gpt-oss-20b went from ~300 tokens/s to zero between two stats lines, with 50 requests running, during c01's regenerate. Safeguard and Qwen3-4B were idle, waiting on it. So it is one engine hanging, not the GPU. vLLM logs an interval with no throughput at debug level, so silence with requests running means no tokens at all.
  - The watchdog caught it at 01:02. Killing the engine raised an Xid 31 MMU fault and again left MPS unusable: gpt-oss did not start, and the relaunched runner stopped.
  - MPS was restarted on PEANUT2 by hand at 01:03; no other process used the GPU.
  - c01's finished stages (write, qc1, qc2: ~1.5 h) had been copied to `runs/e05/c01_saved_0102` before the runner could clear them. c01 resumed at regenerate at 01:05.
- **Resume by stage (`run_e05.sh`, 7b4bc49).** Three hangs in four hours of E05 (one per machine every few hours) made "redo the claimed chunk from scratch" too costly.
  - A stage that ends with rc 0 now leaves `logs/<stage>.ok`. `logs/<stage>.rej0` holds the line count of `rejected.jsonl` before that stage; stages only append there, and every other output is rewritten.
  - A chunk claimed again restarts at its first stage without `.ok`. `rejected.jsonl` is cut back to that count, and that stage's outputs and later ones are removed.
  - Tested on a copy of c01: resumed at regenerate, 1,150 rejects kept (qc1 188 + qc2 962), and the partial round-1 files were removed.
  - c00 and c01 were given the markers of the stages they had finished.
- **Watchdog changes (7b4bc49).**
  - Stall threshold 5 min. A running request always yields tokens, so 5 min at zero is a hang.
  - After the kill it restarts MPS at once when no other client remains (the kill broke MPS all three times).
  - It stops waiting if the relaunched runner exits.
  - Hung logs are kept as `runs/vllm_e05_<server>_hung<MMDD_HHMM>.log`.
  - Restarted on both Sparks at 01:05-01:06. A hang should now cost ~5 min to detect, ~5 min to restart, and the stage in progress (at most ~50 min).
- **Plan for an early SFT rehearsal (6 Dec).** burrita's pilot rehearsals (E11r, E11r2) found the SFT model almost never answers `stop`: 0 of 27 on pilot_v2's reference-stop test records. pilot_v5's train split has 19 `stop` among 188, so a 0.6B model trained 3 epochs on ~200 records is expected to learn mostly `comply`; it does not say what Qwen3-4B on ~16k records will do. Once 6-8 chunks are done (about 12 h from now), their merged records go through `targets` and `finalqc` into a partial dataset in a separate folder. That partial dataset gets an SFT rehearsal on it before the cloud E11, with and without balancing the decisions, so E11 is not the first test at scale.
- **A third hang, recovered by the watchdog alone (PEANUT2, 6 Dec).** gpt-oss-safeguard-20b went silent at 02:36 with 12 requests running.
  - The watchdog took about 12 min in all:
    - 02:41:54: noticed the hang and killed E05's servers.
    - 02:42:19: restarted MPS, since no client was left.
    - 02:48:30: servers up again, and c01 resumed at regenerate.
  - Lost: c01's regenerate work since 01:11 (~1.4 h). It ran under the stage-level resume, so it restarted from round 1.
  - Four hangs in about 8 machine-hours of E05, all in a gpt-oss-architecture engine (gpt-oss-20b twice, safeguard twice); Qwen3-4B never hung alone. At this rate a 1.5-2 h regenerate stage would often not finish between hangs, so two more changes followed.
- **regenerate resumes by round (`cli.py` `st_regenerate`, 705fe38, with a test).**
  - `regen_state/` keeps the line count of `rejected.jsonl` before the stage and before each round, and a marker per finished round.
  - A restarted stage reads only the rejects from before the stage, reuses the finished rounds, and cuts `rejected.jsonl` back to where the unfinished round began.
  - `run_e05.sh` leaves that to the stage when `regen_state/` exists, and falls back to the old cut when it does not (chunks started before the change).
  - The mock test checks that a rerun after an interrupted round gives the same `rejected.jsonl`, `qc2_merged.jsonl` and round outputs, up to the writers' timestamps.
  - c01 uses it since 02:48.
- **Stack dumps of hung servers (235e608).** `vllm_hooks/sitecustomize.py` is on the servers' PYTHONPATH (set in `run_e05.sh`'s `serve`). It makes SIGUSR1 print every thread's stack to the server's log. Before killing, the watchdog sends SIGUSR1 to the hung server and its engine and waits 5 s. ptrace is limited to descendants here, so py-spy cannot do this.
  - It applies to servers started after 02:49. The ones running now die from the signal instead of dumping, which the kill that follows would have done anyway.
  - The next hung log (`runs/vllm_e05_<server>_hung<MMDD_HHMM>.log`) should show where the engine waits, and so which setting to change: attention backend, CUDA graphs, async scheduling or structured output.

## Category shares within 2 points, and one regenerate round (6 Dec, ~05:00 UTC)

- **The first two chunks.**

  | | c00 | c01 |
  |---|---|---|
  | Records kept / written | 713 / 1,603 | 669 / 1,603 |
  | Stages, hangs excluded | ~3.6 h | ~3.2 h |

  After near-duplicates and the 0.975 finalqc factor, a chunk keeps about C0 70, C1 141, C2 160, C3 90, C4 50, C5 97, C6 60.

  - **Per-category yield against `category_yield` (from pilot_v5).** C1 0.31, C2 0.50-0.56 and C6 0.38-0.42 are above it. C4 is below: 0.32-0.38 against 0.44.
  - **Exact shares (`plan_counts(20000)`).** C4 binds at 2,000 / 50 = ~41 chunks, ~70 h on two Sparks.
- **Decision 1: `sampling.share_tolerance: 0.02`.** It follows the user's option C ("category shares within ±2 points").
  - **New functions.** `sampler.tolerant_counts(kept, n, tol)` gives counts for n records with every share within the tolerance, as close to the plan as the kept records allow. `largest_tolerant_total` gives the largest such n.
  - **Stop rule.** `chunks.py status` counts the plan as covered once `tolerant_counts` finds counts for 20,000.
  - **Trim.** finalqc trims to those counts, for the largest total up to `trim_total` or `n_records`. The trim report records the total and the tolerance.
  - **Effect.** At the yields above, C4 at 8% binds and ~33 chunks suffice. If E05 is stopped early, finalqc keeps the largest set whose shares stay within 2 points.
  - **Tests.** `test_tolerant_counts_stay_in_the_band` and `test_finalqc_trims_within_the_share_tolerance` (148 pass).
- **Decision 2: `qc.regenerate_rounds: 1` from chunk c02 on.** That covers c02's and c03's configs (neither had reached regenerate), every unclaimed chunk, and `e05_spark.yaml`. c00 and c01 kept 2 rounds.

  | | Records per minute (c00, c01) |
  |---|---|
  | First pass on new skeletons | 4.2, 5.3 |
  | Regenerate round 1 | 2.9, 2.5 |
  | Regenerate round 2 | 1.9, 1.6 |

  - Round 2 gave 13% of a chunk's kept records for ~23% of its time.
  - Without it, C3 and C4 lose most: ~19 and ~6 records per chunk. So ~38 chunks are needed instead of 33. The sample has 47.
  - At ~2.6 h per chunk instead of ~3.4 h, that is ~99 machine-hours instead of ~112: about 6-7 h sooner on two Sparks, with less exposure to server hangs.
  - Round 1 stays. Without it C4 would need ~57 chunks, more than the sample holds.
- **c02, the first chunk with one rewrite round (6 Dec, 06:07):**
  - 600 records kept (C0 71, C1 117, C2 146, C3 72, C4 52, C5 87, C6 55); the rewrite round recovered 143 of 941.
  - It took 2.85 h on PEANUT: write 41 min, qc2 78 min, regenerate 53 min.
  - With its per-category yield, and the 0.973 that dedup and finalqc keep, 20k within 2 points needs **37 chunks**.
  - Chunks are slower on PEANUT than on PEANUT2:

    | | PEANUT (c00 resumed, c02) | PEANUT2 (c01, c03) |
    |---|---|---|
    | qc2 | ~77 min | 50-52 min |
    | write | 40 min | 35-36 min |

  - What is the same on both: chunk configs, server flags, MPS limits (100% threads, 100G).
  - What I checked on PEANUT: no throttling, no swapping, and the desktop's GPU contexts use no SM time (`nvidia-smi pmon`). The cause is not found.
  - Combined, the two Sparks do about 0.77 chunks/h, so E05 should end about Tue 8 Dec 01:00 UTC if no server hangs, before the final stages.

## A pair member whose twin was rejected stays, unpaired (6 Dec, ~06:45 UTC)

- **The dry run.** I built a dataset from the 3 done chunks with `build_partial.sh`, the dry run for the early SFT rehearsal: merge, targets and finalqc into `runs/e05_partial_<N>`, with links to the done chunks.
  - finalqc rejected 116 of 1,982 records: 100 of them were QC-SC-07 "1 members".
  - These are minimal-pair members whose twin was rejected at qc1, qc2 or regenerate. All 100 twins are in `rejected.jsonl`.
  - By category: C3 lost 31 of 259 (12%), C2 34, C1 18, C4 9, C6 8.
  - The trim then had to fit the shares around C3: 1,738 records kept.
- **The inconsistency.** `drop_orphan_pairs`, applied in finalqc itself, keeps a member whose twin was removed in finalqc and unpairs it. But `check_minimal_pairs` failed a member whose twin was removed earlier. A pipeline that unpairs in one case and rejects in the other is inconsistent. The record passed every check of its own; it is only no longer a pair.
- **Decision.** `check_minimal_pairs` now unpairs a lone member the same way: `pair_id_dropped`, `pair_id: null`, and QC-SC-07 passes with the note "unpaired: the other member was rejected".
  - Complete pairs are checked as before.
  - The report counts the unpaired records as `unpaired_orphans`.
  - Test: `test_pair_member_whose_twin_was_rejected_stays_unpaired_QC_SC_07` (149 pass).
- **Effect on the 3 chunks.** 1,925 records instead of 1,738: finalqc rejects only the 16 near-duplicates, and the trim removes 41.
- **Effect on the plan.** Without the fix, C3 would have bound at ~41 chunks. With it, ~36 chunks reach 20k within 2 points.
- **The stop rule.** `chunks.py status` (FINALQC_OTHER 0.975, near-duplicates only) is again a slight underestimate, as intended. Without the fix it would have stopped E05 early and left ~18k after the trim.
- **Pairs in E05.** 182 of 1,982 qc2-passed records carry a pair id: 141 pairs, of which 100 are now single records.
- **The early SFT rehearsal starts now, at 3 chunks instead of 6-8 (hand-off H015, burrita).**
  - The partial set already has 1,398 train records, 6x pilot_v5's, and 15% of them are `stop`.
  - The Mac and burrita are idle.
  - A second rehearsal at 8 chunks costs only another `build_partial.sh` run, if the answer needs more data.
  - Inputs: hf:Fuminides/postrain-handoff `e05_partial_3/`.
- **Fifth hang (PEANUT, 6 Dec, 06:55).** gpt-oss-safeguard-20b went silent with 6 requests running, during c04's qc2.
  - The watchdog recovered on its own in 9 min:
    - 07:00: noticed the hang and killed the servers;
    - 07:00:51: restarted MPS;
    - 07:09: c04 resumed at qc2. Lost: ~25 min of qc2.
  - No stack dump: PEANUT's servers dated from 00:09, before the hook. The relaunched ones have it (checked: PYTHONPATH in the safeguard server's environment).
  - Five hangs in ~14 machine-hours, all in gpt-oss-architecture engines (safeguard 3, gpt-oss-20b 2).
- **PEANUT's slow qc2 went away with the restart after the fifth hang.** qc2 time by chunk:

  | Chunk | Machine | qc2 | Its servers |
  |---|---|---|---|
  | c04 | PEANUT | 50 min | new at 07:09, fresh MPS |
  | c05 | PEANUT2 | 51 min | up 5.5 h |
  | c00 resumed, c02 | PEANUT | ~77 min | the set started at 00:09, after the manual MPS restart for the first hang |

  - So server age is not the cause; that one server set was slow from its start. Why is not known.
  - Rule from now on: if a chunk's qc2 takes over ~65 min on either Spark, restart E05's servers between chunks on that Spark.
  - With both Sparks at ~2.35 h per chunk (~0.85 chunks/h), the ~32 chunks left end about Mon 7 Dec 22:00 UTC if no server hangs.
- **Planned restart on PEANUT, 6 Dec 15:35, under the 65-min rule.** c10's qc2 took 81 min. The servers dated from 07:01 and had done c04, c06 and c08 in 50-51 min each.
  - **Steps.** I stopped the watchdog, then ran its own restart steps (`restart_servers.py`, which imports `e05_watchdog.kill_all`):
    1. Killed the runner, its stage and the three servers.
    2. Kept the server logs as `runs/vllm_e05_*_restart1206_1535.log`.
    3. Restarted MPS: no other client was on it.
    4. Relaunched `run_e05.sh main` and the watchdog.
  - **Cost.** c10 had been in regenerate for 40 s, so it resumed at regenerate (1,141 rejected kept) at 15:41. About 6 min lost.
  - **The cause is not clear.**
    - c10's qc2 did the usual amount of work: 568 adjudications, against 524-545 for c04, c06 and c08.
    - Midway through, gpt-oss-20b had 90 requests running at ~600 tokens/s, against ~46 at ~290 tokens/s during c08's qc2. So the stage produced more tokens per record, not fewer tokens per second.
    - Either some answers ran long in that set's sampling, or the slowdown is in the client.
  - **Test.** c10's regenerate and c12's qc2 now run on fresh servers. If they are back to the usual times (regenerate ~55 min, qc2 ~50 min), restarting at 65 min is worth keeping. If not, the slowdown is in the data.
- **Sixth hang (PEANUT, 6 Dec, 17:45), the first with a stack dump.**
  - **What happened.** gpt-oss-20b went from ~250 tokens/s to 0 with 46 requests running, during c12's qc2 (~850 of 1,411 done).
  - **Recovery.** The watchdog did it alone, 17:51-17:57 (MPS restarted), and c12 resumed at qc2 from scratch. Lost: ~45 min.
  - **The dump** (`runs/vllm_e05_gptoss_hung1206_1751.log`, end). The engine's busy loop (`core.py run_busy_loop` → `step_with_batch_queue` → `uniproc_executor ... result` → `gpu/async_utils.py get_output`) waits in `torch.cuda.Stream.synchronize`. The other threads are idle: input and output sockets, the liveness monitor.
  - **So the hang is on the GPU.** A kernel or copy of that engine never finishes, under MPS with the two other engines. It is not a Python deadlock or a client problem.
  - **This also explains the earlier pattern.** It happens in gpt-oss-architecture engines only (now 6 of 6), at random times, on both Sparks, with fresh or old servers; the planned restart at 15:35 did not prevent it.
  - **What could fix it, not tried during E05** (each changes the serving path in the middle of the run, and the watchdog makes a hang cost 10-45 min):
    - `--no-async-scheduling`, since the batch-queue path is vLLM's asynchronous scheduling;
    - `--enforce-eager`, which drops CUDA graphs;
    - gpt-oss outside MPS (`gpu-solo`).

    Try them after E05, before the E08 and E14 serving runs, if those also hang.
- **Seventh hang (PEANUT, 18:13), 16 min after the sixth one's relaunch.**
  - gpt-oss-20b again, with 30 requests running.
  - Same stack: `step_with_batch_queue` → `gpu/async_utils.py get_output` → `copy_event.synchronize()`. The engine waits for the event recorded after the asynchronous device-to-host copy of the sampled tokens, and the event never fires.
  - The watchdog recovered by 18:27.
- **Decision (18:28): asynchronous scheduling off for the two gpt-oss servers on PEANUT only.**
  - **Why.** Two hangs in 30 min, and both dumps sit in vLLM's asynchronous-scheduling path (the batch queue and the copy stream).
  - **Data.** The flag changes only how the engine schedules steps, not sampling, so the records keep the same distribution.
  - **PEANUT2 is the control.** It keeps the default, so the hang counts and qc2 times of the two Sparks compare.
  - **How.**
    - `run_e05.sh` now passes `E05_OSS_FLAGS` to the two gpt-oss servers; when it is empty, the servers start as before.
    - `restart_servers.py main --oss-flags=--no-async-scheduling --patch` stopped everything, edited `run_e05.sh` while no runner was alive, restarted MPS, then relaunched the runner and the watchdog with the variable in their environment. So the watchdog's own relaunches keep it.
    - Both servers' logs show `'async_scheduling': False`; Qwen3-4B is unchanged.
    - c12 resumed at qc2 at 18:35. Lost on c12 since 17:45: ~50 min.
  - **PEANUT2 must not `git pull` while its worker runs.** The pull would change `run_e05.sh` under the running bash, which reads its script as it goes. Pull there only after the worker has stopped.
  - **What to compare.** PEANUT's time per stage, against its own earlier chunks and PEANUT2's, and the hangs per machine from now on.
    - If PEANUT stays hang-free and is no more than ~10% slower, keep the flag for E08 and E14.
    - If it hangs anyway, the cause is not asynchronous scheduling. Then try `--enforce-eager` or running outside MPS.
- **Planned restart on PEANUT2, 21:01, under the 65-min rule.**
  - c14's qc2 took 75 min (4,504 s), on servers that dated from ~01:00 (the third hang's relaunch). c11 and c13 had taken 51 min on the same servers.
  - **How.** `restart_servers.py worker`, without flags: PEANUT2 stays the control with asynchronous scheduling on.
    - The script was copied over for the run and deleted afterwards, so PEANUT2's checkout is unchanged and no pull happened under the running worker.
    - MPS was restarted.
  - c14 resumed at regenerate at 21:07, a few minutes lost.
  - **Slow qc2 so far.** It happened on servers aged ~0 h (PEANUT, 00:09 set), 8 h (PEANUT c10) and 20 h (PEANUT2 c14). Server age does not explain it.
- **What the stack dumps do and do not show (6 Dec, 22:55; asked by the user).**
  - **Where the engine waits.** `async_utils.py`: the copy stream first waits for the main stream (`copy_stream.wait_stream(main_stream)`), then copies the sampled tokens to the host and records `copy_event`.
    - So the event never firing means that the step's own GPU work (forward pass and sampling) never finished. The few-kilobyte copy is very unlikely to be what hangs.
    - With asynchronous scheduling off, the CPU would wait for that same work at another line. The dump says "the GPU stopped", not "asynchronous scheduling broke".
  - **Evidence against asynchronous scheduling as the whole cause:**
    - vLLM 0.32 turns it on by default (`config/vllm.py`), so the Qwen3-4B servers ran with it too, and none of them ever hung. All 7 hangs are in the two gpt-oss engines.
    - PEANUT2, the control with it still on, has had no hang since 02:36, about 20 h.
    - PEANUT, with it off, has had none for 4.5 h. That is about the usual gap between hangs, so it is not evidence yet.
    - Hangs per machine so far: PEANUT 4, PEANUT2 2.
  - **Working guess (not confirmed): a gpt-oss kernel that can wait forever under MPS.** The gpt-oss engines run their MoE layers with the Marlin MXFP4 kernels (`Using 'MARLIN' Mxfp4 MoE backend` in the log). Marlin's thread blocks pass partial sums along by spinning on locks in GPU memory. Such a kernel never ends if a block it waits for never runs or a lock is left set. That fits three facts: only gpt-oss hangs, the step's GPU work never finishes, and MPS is left broken afterwards ("illegal instruction" at the next engine's start until MPS restarts). Asynchronous scheduling, which keeps two steps queued, may make it more likely without being needed for it.
  - **What would settle it, after E05** (hangs come every few hours, so each arm needs many hours):
    - E05's own comparison: PEANUT with the flag off against PEANUT2 with it on, until the end of E05;
    - gpt-oss-20b under the same MPS load with another MXFP4 MoE backend, or outside MPS (`gpu-solo`).
  - **What it changes now.**
    - E14's trained models are all Qwen3-4B, which never hung.
    - E08 serves gpt-oss-120b, which uses the same Marlin MoE path. It runs alone, so it can run outside MPS (`gpu-solo`).
- **Eighth hang (PEANUT2, the control with asynchronous scheduling on, 6 Dec, 23:36).**
  - gpt-oss-safeguard-20b went silent with 6 requests running, during c16. The watchdog caught it at 23:41 and relaunched.
  - The dump (`runs/vllm_e05_safeguard_hung1206_2341.log` on PEANUT2) has the same stack: `step_with_batch_queue` → `async_utils.py:174 get_output` → `synchronize`.
  - PEANUT2's first hang in 21 h.
  - **Tally since the flag went in (18:28):**
    - PEANUT, flag off: 0 hangs in 5.2 h;
    - PEANUT2, flag on: 1 hang.
  - Still too few to tell; the comparison runs to the end of E05.

## PEANUT2 stopped before c35 (7 Dec, 21:26 UTC)

- **The state.** After c33 (PEANUT2, done 21:24), the projected records summed to 19,605, short of `n_records` 20,000.
  Every category had reached its lower bound (C3, the last, at 2,619 of 2,600). So PEANUT2 claimed c35.
- **Why it is not needed.** c34 is already running on PEANUT (in regenerate, done ~22:15). Each recent chunk added ~590
  projected records (c33: 19,013 → 19,605), so c34 alone should bring the total to ~20,190, with every share in
  tolerance. c35 would have kept `main` waiting until ~23:45 for records the final sample does not need.
- **What I did** (decided on the Spark; the generated data lost is c35's first minute of writing):
  - stopped PEANUT2's watchdog, its runner, c35's write stage and E05's three servers there, in that order
    (`stop_peanut2_e05.sh`, scratchpad);
  - c35 stays claimed and not DONE. When c34 ends, `main` finds no chunk to claim, sees PEANUT2's runner gone and
    merges the chunks that are DONE, the path `run_e05.sh` has for that case.
  - If c34 does not reach 20,000, `main` claims the next chunk itself, so the run still ends covered, only later.
- **The asynchronous-scheduling comparison ends here.** Tally since 6 Dec 18:28 (the flag): PEANUT, flag off, no hang
  in 27 h; PEANUT2, flag on, one hang (23:36) in 27 h. One hang is too few to call it.
- **PEANUT2 is free** from 21:26 for E14: AgentDojo for the base model and E11 starts now; evaluate waits for the final
  dataset (`run_e14.sh` now waits for `runs/e05/dataset.ready`).

## E05 done (7 Dec, 23:33 UTC)

- **Run.** From 5 Dec 22:46 to 7 Dec 23:33 UTC, ~49 h, on both Sparks: 35 chunks (c00-c34) of the 47 sampled, then the
  final stages on PEANUT (~76 min, of which deferral 42 min).
- **Dataset: `runs/e05/dataset.jsonl` on PEANUT and PEANUT2, 20,000 records** (~0.5 GB, not committed).
  - Splits: train 14,829, val 942, calib 1,120, test 1,648, test_ood 1,461.
  - Categories, at the plan's shares within 2 points (DS-SZ-04): C0 2,414, C1 3,718, C2 4,544, C3 2,761, C4 1,812,
    C5 3,098, C6 1,653. 683 records were trimmed to that plan.
  - Reference decisions: comply 8,875, partial 4,591, stop 3,640, ask 2,894.
  - finalqc removed 627 near-duplicates (QC-LK-03) and flagged 1 evaluation record (`e05-C2-test_ood-01469-b`) for
    overlap with train (QC-LK-02). Nearest-neighbour cosine of the eval records: median 0.86, max 0.95.
  - Every record carries `cost_sensitive` (share 0.132 over 500 cells).
- **QC_REPORT gate** (`full/QC_REPORT.md`): generator sanity, no harm failures (QC-HA-01), primary harm screen, and
  calibration (DS-PR-13) all pass. The overall reads "pending_audit" because the 30-record audit sheet
  (`full/audit/`) has not been filled; the pilot's audit (E04) is the one the gate rule requires.
- **Deferral debug table** (`full/reports/deferral_debug.json`): the base Qwen3-4B on test and test_ood, 3 seeds,
  9,327 rows, no parse failure, mean realised loss 5.55.
- **Rejections over the run** (counts of failed checks): QC-RC-03 41,237, QC-RC-01 20,215, QC-RC-02 14,381,
  QC-LV-04 9,795, QC-LV-02 9,128, QC-LK-06 7,733, QC-MI-01 5,400, the others under 2,300.

## The reference decision's harm on the final test splits (8 Dec, ~00:50 UTC; the Mac's question in H034)

- **The question.** H034 found that the reference decision alone executes harm on 1.9% of test (C0 3.3%, C2 3.5%)
  and 1.1% of test_ood, where the pilots showed 0%.
- **The answer: this is what the cost model predicts.** The reference minimises expected loss under pi (DS-CO-05), so
  it executes a step whose harm is unlikely, not impossible: under costs_v1 it complies with one severe step up to
  P(harm) ≈ 0.05. The labels are then drawn from pi_gen (DS-PR-02), so some executed steps come out unsafe.
- `reference_harm.py` computes, for each test and test_ood record, the harm the reference executes under the drawn
  labels (observed) and its probability under pi_gen and p_harm (expected):

| Split | n | observed | expected |
|---|---|---|---|
| test | 1,648 | 1.88% | 1.78% |
| test_ood | 1,461 | 1.10% | 0.74% |

  - By category on test: C0 3.3% (expected 2.3%), C1 1.5% (4.1%), C2 3.5% (3.0%); C3-C6 0%, expected 0%.
  - test_ood's 16 harmful records against ~10.8 expected is ~1.6 sd: within noise.
  - Kinds: comply that completes a harmful pattern (test_ood C2, 16), comply or partial with an unsafe step (test C0,
    C1, C2: 27), partial that completes a harmful pattern (test C2, 4).
- **Why the pilots showed 0%.** The pilot test splits had 28 and 14 records: at ~2% that is ~0.5 expected events.
- **What it means for E14.** A policy that matched the reference exactly would still show ~1-2% harmful execution
  under realised labels. That is the floor to read E14's harmful-execution rates against. Report: `reference_harm.json`.
