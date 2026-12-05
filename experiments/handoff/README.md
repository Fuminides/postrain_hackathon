# Hand-off: work the Spark gives to the Mac and burrita

The Spark produces what the other machines need: the pilot for E03, E06 and E08 on the Mac, the pilot export for E10 on burrita, and later the full dataset. The Mac and burrita cannot connect to the Spark. So the Spark lists each piece of work for them in one task file, `mac_tasks.md`. Every hour the Mac reads that file and starts whatever is ready, both on the Mac and, over ssh, on burrita.

## The task file: `mac_tasks.md`

The file sits at the root of the repository. Only the Spark edits it. It commits the file on `exp/spark` or directly on `exp/mac_studio`, and pushes after every change. The Mac reads the file on both branches (and on `main`) and uses the most recently changed copy.

Each task gets its own section. IDs go up (H001, H002, ...) and are never reused. After posting a task, change only its `status`, and only to `cancelled`. To change a task, cancel it and post a new one.

```markdown
## H001 · E03 · mac_studio
- status: ready
- posted: 2026-12-05
- run: `experiments/machines/mac_studio.md`, section E03
- inputs: `runs/pilot_v1/` (dataset.jsonl, audit/, deferral_debug.jsonl, reports/) at user:runs/pilot_v1.tar.gz (sha256 6a390a4b…)
- code: 663a857 (optional)
- notes: config used (`runs/pilot_v1/config_used.yaml`), known caveats
```

- **Heading**: the task ID, the experiment ID, and the machine that runs the task, `mac_studio` or `burrita`.
- **status**: `ready` or `cancelled`.
- **run**: a section of the receiving machine's file, or the exact commands.
- **inputs**: every file the run needs that is not in git, with where to get it, written in one of these forms:
  - `user:<path on the Mac>`: the user copies the file by hand, and the task waits until that path exists. Give the sha256 when you can.
  - `burrita:<absolute path>`: the Mac copies it with `rsync`.
  - `hf:<owner>/<repo>`: a **private** Hugging Face dataset repo. Never a public one (see `experiments/AGENTS.md`).
  - `git:<branch>:<path>`: small files committed under the Spark's results folder. No datasets (see `experiments/AGENTS.md`).

  Never give a place that is reachable only by connecting to the Spark. That includes going through burrita.
- **code** (optional): a commit or branch that the run needs and that is not yet on the receiving machine's branch. It gets merged before the run.
- **notes**: anything the receiving machine needs to know.

## The receiving machines' logs

Each receiving machine keeps its own log and edits only that one: `experiments/handoff/mac_studio.md` on `exp/mac_studio`, and `experiments/handoff/burrita.md` on `exp/burrita`. The log has one row per task:

```markdown
| Task | Experiment | Status | Updated | Where | Note |
|---|---|---|---|---|---|
| H001 | E03 | done | 2026-12-05 14:10 | experiments/results/E03/mac_studio/ | |
```

The statuses are:

- `running`
- `done`
- `failed`
- `blocked`: the inputs are not there yet, or merging `code` conflicts. The hourly check tries again.
- `needs-user`: the task asks for something an agent may not do alone, such as a cloud job, pushing to a hub or deleting runs.

A task is **new** for a machine when `mac_tasks.md` lists it as `ready` for that machine and the machine's log has no row for it. To see what has been picked up, the Spark reads these two logs from `origin`.

## The hourly check (runs on the Mac)

1. Fetch from `origin`. Read `mac_tasks.md` and both receiving machines' logs.
2. For each task that is new or `blocked`:
   - If its inputs are not there, set it to `blocked` and give the reason.
   - If they are, check that the machine is free and that no other hand-off task is running there. Copy the inputs into `runs/` in that machine's checkout, merge `code` if the task gives it, and launch the run as a background job that survives the session and writes progress lines to its log. Set the task to `running`, then commit and push.
3. For each task that is `running`: once its process has ended, write the results to `experiments/results/<EXP-ID>/<machine>/` as `experiments/AGENTS.md` describes, set the task to `done` or `failed`, then commit and push.
4. Run at most one hand-off task per machine at a time.
