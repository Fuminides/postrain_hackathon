# Hand-off: work the Spark gives to the Mac and burrita

The Spark produces what the other machines need: the pilot for E03, E06 and E08 on the Mac, the pilot export for E10 on burrita, and later the full dataset. The Mac and burrita cannot connect to the Spark. So the Spark posts each piece of work for them in a task file. Every hour the Mac reads that file and starts whatever is ready, both on the Mac and, over ssh, on burrita.

## The Spark's task file

The file is `experiments/handoff/spark.md` on the `exp/spark` branch. Only the Spark edits it, and it pushes after every change, because the other machines read it from `origin/exp/spark`.

Each task gets its own section. IDs go up (H001, H002, ...) and are never reused. After posting a task, change only its `status`, and only to `cancelled`. To change a task, cancel it and post a new one.

```markdown
## H001 · E03 · mac_studio
- status: ready
- posted: 2026-12-05
- run: `machines/mac_studio.md`, section E03
- inputs: `runs/pilot_v1/` (dataset.jsonl, audit/, deferral_debug.jsonl, reports/) at hf:<owner>/<private-repo>
- code: 663a857 (optional)
- notes: config used (`results/E02/spark/pilot_spark.yaml`), known caveats
```

- **Heading**: the task ID, the experiment ID, and the machine that runs the task, `mac_studio` or `burrita`.
- **status**: `ready` or `cancelled`. Post a task as `ready` only when its inputs are already at the place `inputs` names.
- **run**: a section of the receiving machine's file, or the exact commands.
- **inputs**: every file the run needs that is not in git, with where to get it, written in one of these forms:
  - `burrita:<absolute path>`: the Mac copies it with `rsync`.
  - `hf:<owner>/<repo>`: a **private** Hugging Face dataset repo. Never a public one (see `AGENTS.md`).
  - `git:<branch>:<path>`: small files committed under the Spark's results folder. No datasets (see `AGENTS.md`).
  - `user:<path on the receiving machine>`: the user copies the files by hand, and the task waits until that path exists.

  Never give a place that is reachable only by connecting to the Spark.
- **code** (optional): a commit or branch that the run needs and that is not yet on the receiving machine's branch. It gets merged before the run.
- **notes**: anything the receiving machine needs to know.

## The receiving machines' files

Each receiving machine keeps its own file and edits only that one: `experiments/handoff/mac_studio.md` on `exp/mac_studio`, and `experiments/handoff/burrita.md` on `exp/burrita`. The file has one row per task:

```markdown
| Task | Experiment | Status | Updated | Where | Note |
|---|---|---|---|---|---|
| H001 | E03 | done | 2026-12-05 14:10 | results/E03/mac_studio/ | |
```

The statuses are:

- `running`
- `done`
- `failed`
- `blocked`: the inputs are not reachable yet, or merging `code` conflicts. The hourly check tries again.
- `needs-user`: the task asks for something an agent may not do alone, such as a cloud job, pushing to a hub or deleting runs.

A task is **new** for a machine when the Spark's file lists it as `ready` for that machine and the machine's own file has no row for it. To see what has been picked up, the Spark reads these two files from `origin`.

## The hourly check (runs on the Mac)

1. Fetch from `origin`. Read `origin/exp/spark:experiments/handoff/spark.md` and both receiving machines' files.
2. For each task that is new or `blocked`:
   - If its inputs are not reachable, set it to `blocked` and give the reason.
   - If they are, check that the machine is free and that no other hand-off task is running there. Copy the inputs into `runs/` in that machine's checkout, merge `code` if the task gives it, and launch the run as a background job that survives the session and writes progress lines to its log. Set the task to `running`, then commit and push.
3. For each task that is `running`: once its process has ended, write the results to `results/<EXP-ID>/<machine>/` as `AGENTS.md` describes, set the task to `done` or `failed`, then commit and push.
4. Run at most one hand-off task per machine at a time.
