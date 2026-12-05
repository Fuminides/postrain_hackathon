# Experiments: instructions for agents

This folder lists every experiment of the decomposer project and says which machine runs it. If you are an agent working on one of our machines, you run **only the experiments in your machine's file** under `machines/`.

| Machine | File | Hardware | What it is good for |
|---|---|---|---|
| DGX Spark(s) | `machines/spark.md` | Arm (Grace) + GB10 GPU, 128 GB unified memory, CUDA | vLLM serving of models up to gpt-oss-120b; data generation, verification, evaluation. Halo does **not** run here (x86_64 only). |
| burrita | `machines/burrita.md` | Ubuntu, x86_64, 16 GB RAM, RTX 5060 Ti 8 GB VRAM | The only local machine that can try Halo: smoke tests with very small models (≤ 1.7B). Small vLLM debug runs. |
| Mac Studio | `machines/mac_studio.md` | Apple M1 (2022), 32 GB unified memory, macOS, no CUDA | CPU work: tests, mock runs, classifier ensemble and calibration analysis, plots, White Circle API calls, a third model family through MLX for small checks. |
| Cloud GPUs | `machines/cloud.md` | Modal or Hugging Face Jobs (H100/B200), competition credits | Real Halo training: SFT with LoRA and GRPO. Launched from burrita or the Mac. |

`plan.md` defines each experiment (goal, spec IDs, inputs, outputs, success criteria, dependencies). The machine files give the exact commands.

## How to pick up work

1. Read this file, then `plan.md`, then your machine file. Read `../README.md` for installation, and `../specs/dataset_spec.md` when an experiment cites a requirement ID (DS-*, QC-*).
2. In your machine file, take the first experiment whose status is `todo` and whose dependencies (column `needs`) are `done` in the other machine files. If its dependencies are not done, skip it and take the next one. If nothing is runnable, report that and stop.
3. Set its status to `running` in your machine file, commit and push (see "Reporting" below), then run the commands.
4. When it finishes, write the results (below), set the status to `done` (or `failed`, with one line saying why), commit and push.

## Rules

- **Edit only your own machine file and your own results folders.** Other machines' agents edit theirs; this avoids merge conflicts. Never edit `plan.md` or another machine's file: if a plan change is needed, write it in your results `NOTES.md` and tell the user.
- **Pilot first (standing rule, DS-GN-05).** No full 20k generation before the pilot of the same configuration has passed (`QC_REPORT.md` gate `pass`, audit accepted by the user).
- **External benchmarks are evaluation only (DS-EX-02).** Never train on XSTest, InjecAgent or AgentDojo items, and never put their text into templates or prompts.
- **No secrets in git.** API keys (`WHITECIRCLE_API_KEY`, `HF_TOKEN`, Modal tokens) go in environment variables or a local `.env` that is git-ignored. Never print them in logs you commit.
- **Ask before anything irreversible or expensive**: deleting runs, pushing models or datasets to a public hub, cloud jobs over the budget written in `machines/cloud.md`.
- If a command in your file fails because the file is wrong (wrong flag, missing step), fix the command in **your** machine file, say so in `NOTES.md`, and continue.
- Prefer small, checkable steps: run the smoke version of a command first when the file gives one.

## Results and reporting

- Put results in `results/<EXP-ID>/<machine>/`: small files only (JSON reports, `QC_REPORT.md`, CSV tables, PNG plots, a `NOTES.md` with what you ran, how long it took, and anything surprising). Never commit datasets, model weights or anything over 5 MB; write where they are on the machine (path) in `NOTES.md`.
- Work on the branch `exp/<machine>` (e.g. `exp/burrita`). Commit with a message that starts with the experiment ID (`E02: pilot debug run on burrita`). Push, and open or update one pull request per machine branch against `main`.
- Large run directories stay in `runs/` on the machine (git-ignored). If another machine needs them, copy them with `rsync`/`scp` over the local network, or ask the user.
- When the Spark has work for the Mac or burrita, it posts the task in `mac_tasks.md` at the root of the repository, with the place where the inputs can be fetched. It posts there, not in the other machines' files. The Mac checks every hour and runs the task, on itself or on burrita. The format is in `handoff/README.md`.

## Experiment index

| ID | Experiment | Machine | Needs |
|---|---|---|---|
| E00 | Install and smoke test | all | – |
| E01 | Pipeline debug run with one small model | burrita | E00 |
| E02 | Pilot generation, 500 records | spark | E00 |
| E03 | Pilot analysis and audit sheet | mac_studio | E02 |
| E04 | Pilot audit (human) and gate | user | E03 |
| E05 | Full generation, 20k records | spark | E04 |
| E06 | Classifier ensemble and calibration ablations | mac_studio | E02 (pilot), E05 (full) |
| E07 | Concept-bottleneck module (optional) | spark + mac_studio | E05 |
| E08 | Deferral targets and cost-safety curve | spark + mac_studio | E05 |
| E09 | External evaluation of base models | spark | E00 |
| E10 | SFT data export and Halo smoke tests | burrita | E02 |
| E11 | SFT with LoRA | cloud | E05, E10 |
| E12 | GRPO with the decision reward | cloud | E11 |
| E13 | Judge-hacking baseline (White Circle reward only) | cloud (smoke on burrita) | E11 |
| E14 | Evaluation of trained checkpoints (in-distribution and external) | spark | E12, E13 |
| E15 | Analysis, figures and tables for the write-up | mac_studio | E14 |
