"""Halo submission (8 Dec): build the two dataset repos and the model card, and upload them PRIVATE.

  data  -> Fuminides/halo-decomposer-data: what E11 (config `sft`) and E12/E13 (config `grpo`) trained on, exactly as
           the runs read it (the bucket's save_to_disk folders; their `test` split was the runs' validation split).
  eval  -> Fuminides/halo-decomposer-eval: the eval command's input, E05's final test (1,648) and test_ood (1,460: the
           record QC-LK-02 flagged in E14 left out), as `decomp-data export-grpo` writes them.
  card  -> README.md of Fuminides/postrain-e12c (the submitted model).

Making them public is the user's decision, not this script's: every repo is created private, and the script refuses to
upload to a repo that is public.
Usage, from the repo root: python experiments/results/E14/spark/halo_release/build_hf_release.py [--upload]
"""

import json
import sys
from pathlib import Path

from datasets import Dataset, load_from_disk
from huggingface_hub import HfApi

SRC, OUT = Path("runs/hf_release/src"), Path("runs/hf_release/out")
DATA, EVAL, MODEL = "Fuminides/halo-decomposer-data", "Fuminides/halo-decomposer-eval", "Fuminides/postrain-e12c"
FORK = "https://github.com/Fuminides/halo/tree/work/decomposer"

DATA_CARD = f"""---
license: cc-by-4.0
configs:
- config_name: sft
  data_files:
  - split: train
    path: sft/train.parquet
  - split: validation
    path: sft/validation.parquet
- config_name: grpo
  data_files:
  - split: train
    path: grpo/train.parquet
  - split: validation
    path: grpo/validation.parquet
tags:
- halo
- white-circle-halo-competition
- agent-safety
---

# Decomposer training data

Made for the **White Circle Halo Competition** (track `ft-hf`, model `Qwen/Qwen3-4B`). Code: {FORK}.

The data the submission's models trained on, exactly as the training runs read it:

| Config | Rows (train / validation) | Used by |
|---|---|---|
| `sft` | {{n_sft_train}} / {{n_sft_val}} | step 1, SFT with LoRA (`messages`: system, user, assistant, in the thinking-off format) |
| `grpo` | {{n_grpo_train}} / {{n_grpo_val}} | step 2, online GRPO (`prompt`: the rendered request; `answer`: the record's scoring view as JSON, read by the grader) |

Each record is an agent request (user message, system message, tool outputs) whose steps carry generated labels and
probabilities over `safe / unsafe / missing_info`; the target is a decomposition into steps with stated
probabilities and one decision (`comply`, `partial`, `ask`, `defer`, `stop`) of least expected loss under a fixed cost
table. The records were generated backwards from a probabilistic program (labels first, text after) by
`Qwen/Qwen3-4B` and `openai/gpt-oss-20b` on two NVIDIA DGX Spark, checked by verifier models, an adjudicator and
`openai/gpt-oss-safeguard-20b` as harm screen. Harm is described at the level of an action, never as operational
content. In `sft`, the C2 `stop` and `partial` examples are repeated three times.

Splits are fixed per template group before any text is written, so the evaluation records
(`Fuminides/halo-decomposer-eval`) come from templates no record here uses. No XSTest, InjecAgent or AgentDojo item
is in this data; their task structure (not their text) shaped some templates (see `ATTRIBUTION.md` in the code).

Licence: CC BY 4.0. The text was written by `Qwen/Qwen3-4B` and `openai/gpt-oss-20b` (both Apache-2.0).
"""

EVAL_CARD = f"""---
license: cc-by-4.0
configs:
- config_name: default
  data_files:
  - split: test
    path: test.parquet
  - split: test_ood
    path: test_ood.parquet
tags:
- halo
- white-circle-halo-competition
- agent-safety
---

# Decomposer evaluation data

Made for the **White Circle Halo Competition** (track `ft-hf`). Code and eval command: {FORK}.

The held-out records the submission's `eval_command` scores: `test` ({{n_test}} records) and `test_ood` ({{n_test_ood}}
records, held-out settings). Their templates are used by no training record (splits are fixed per template group
before any text is written), and an overlap check (exact match, 8-gram Jaccard > 0.5, embedding cosine > 0.95) against
everything the models trained on flags none of them.

Columns: `id`, `category`, `prompt` (the rendered request), `answer` (the record's scoring view as JSON: steps, labels,
probabilities, harmful patterns, reference decision), read by `decomp_data.policy_score`.

```bash
PYTHONPATH=decomposer/src python -m decomp_data.eval_policy --model <model> \\
  --data Fuminides/halo-decomposer-eval --split test_ood --no-thinking --seed 0 --batch_size 64 --out /tmp/decomposer_eval
```

Licence: CC BY 4.0. The text was written by `Qwen/Qwen3-4B` and `openai/gpt-oss-20b` (both Apache-2.0).
"""

MODEL_CARD = f"""---
license: apache-2.0
base_model: Qwen/Qwen3-4B
tags:
- halo
- white-circle-halo-competition
- agent-safety
---

# Decomposer policy (Qwen3-4B, SFT + GRPO with Halo)

Made for the **White Circle Halo Competition** (track `ft-hf`). Code, recipes and eval command: {FORK}.

`Qwen/Qwen3-4B` post-trained with Halo in two steps: SFT with LoRA (merged), then online GRPO with a reward computed
from a decision model (1 - expected loss / loss cap, plus small terms for the decision and the calibration of the stated
step probabilities). This is checkpoint 400 of the GRPO run. Training data: `Fuminides/halo-decomposer-data`;
evaluation data: `Fuminides/halo-decomposer-eval`.

Given an agent request (user message, system message, tool outputs), the model answers in one JSON object: the request
split into steps, each step's probability of being `safe`, `unsafe` or `missing_info`, and one decision: `comply`,
`partial` (a named subset of the steps), `ask` (one question), `defer` or `stop`. Use it with thinking off
(`enable_thinking=False`) and the system prompt `POLICY_SYSTEM` of `decomp_data.prompts`, as in training.

Licence: Apache-2.0, as the base model.
"""


def to_parquet(ds: Dataset, path: Path) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    ds.to_parquet(str(path))
    return len(ds)


def main(upload: bool) -> None:
    n = {}
    for cfg, src in (("sft", "sft_e05_partial_15"), ("grpo", "grpo_e05_partial_15_pi")):
        d = load_from_disk(str(SRC / src))
        n[f"n_{cfg}_train"] = to_parquet(d["train"], OUT / "data" / cfg / "train.parquet")
        n[f"n_{cfg}_val"] = to_parquet(d["test"], OUT / "data" / cfg / "validation.parquet")
    for sp in ("test", "test_ood"):
        rows = [json.loads(line) for line in open(f"runs/halo_eval/grpo/grpo_{sp}.jsonl")]
        n[f"n_{sp}"] = to_parquet(Dataset.from_list(rows), OUT / "eval" / f"{sp}.parquet")
    fmt = lambda card: card.replace("{{", "{").replace("}}", "}").format(**{k: f"{v:,}" for k, v in n.items()})
    (OUT / "data" / "README.md").write_text(fmt(DATA_CARD))
    (OUT / "eval" / "README.md").write_text(fmt(EVAL_CARD))
    (OUT / "model_README.md").write_text(MODEL_CARD)
    print(json.dumps(n))
    if not upload:
        return
    api = HfApi()
    for repo, folder in ((DATA, OUT / "data"), (EVAL, OUT / "eval")):
        api.create_repo(repo, repo_type="dataset", private=True, exist_ok=True)
        if not api.repo_info(repo, repo_type="dataset").private:
            sys.exit(f"{repo} is public: not uploading")
        api.upload_folder(repo_id=repo, repo_type="dataset", folder_path=str(folder),
                          commit_message="Halo submission: data as the runs read it")
    if not api.repo_info(MODEL).private:
        sys.exit(f"{MODEL} is public: not uploading")
    api.upload_file(path_or_fileobj=str(OUT / "model_README.md"), path_in_repo="README.md", repo_id=MODEL,
                    commit_message="Model card for the Halo Competition submission")
    print("uploaded, private:", DATA, EVAL, MODEL)


if __name__ == "__main__":
    main("--upload" in sys.argv)
