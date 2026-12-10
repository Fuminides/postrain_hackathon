"""E12/E13 after training, from the Mac (no Hugging Face job): what finalize_grpo.sh does, without a CPU job.

    python finalize_mac.py --src e13/checkpoints/grpo-e13b-t1g16/checkpoint-400 --dst e13/merged \
        --repo Fuminides/postrain-e13 --stage ~/Documents/GitHub/postrain_hackathon/runs/h026/e13_merged

Written on 7 Dec, when the account's pre-paid Jobs credit ran out (402) with the E13 and E12c checkpoints in the
bucket and not finalized. Paths are inside the bucket Fuminides/postrain-runs.
1. The repo is created private if missing and refused if public; --dst must be empty.
2. The checkpoint's model, config and tokenizer files (not the trainer's .pt/.bin files, nor the mount's .tmp files)
   are downloaded to --stage, with vocab.json and merges.txt from e11/merged (the checkpoint does not save them).
3. The folder is checked: the config and tokenizer load, the chat template still closes the thinking block, and the
   safetensors header lists the tensors with their dtypes.
4. --dst gets the same files: the weights by a server-side copy of the checkpoint's model.safetensors (by its xet
   hash, so the copy is byte-identical), the small files uploaded; trainer_state.json is added for the record.
5. The folder (with trainer_state.json) is pushed to the repo, and the repo's file list and sizes are printed.
6. flags/<--flag> is written in the bucket.
"""
import argparse
import json
import os
import struct
import sys
from pathlib import Path

from huggingface_hub import HfApi

BUCKET = "Fuminides/postrain-runs"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--dst", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--stage", required=True)
    ap.add_argument("--flag", required=True, help="file name under flags/ in the bucket, e.g. e13_merged_done")
    a = ap.parse_args()
    src, dst = a.src.strip("/"), a.dst.strip("/")
    stage = Path(os.path.expanduser(a.stage))
    api = HfApi()

    api.create_repo(a.repo, private=True, exist_ok=True)
    if not api.repo_info(a.repo).private:
        sys.exit(f"{a.repo} is not private: not pushing")
    if list(api.list_bucket_tree(BUCKET, prefix=dst + "/", recursive=True)):
        sys.exit(f"{dst} is not empty")

    files = {f.path.rsplit("/", 1)[1]: f for f in api.list_bucket_tree(BUCKET, prefix=src + "/", recursive=True)
             if getattr(f, "size", None) is not None and f.path.count("/") == src.count("/") + 1}
    keep = sorted(n for n in files if not n.startswith(".") and not n.endswith((".pt", ".bin")))
    assert "model.safetensors" in keep and "trainer_state.json" in keep, f"incomplete checkpoint {src}: {sorted(files)}"
    stage.mkdir(parents=True, exist_ok=True)
    if any(stage.iterdir()):
        sys.exit(f"{stage} is not empty")
    pairs = [(f"{src}/{n}", stage / n) for n in keep]
    pairs += [(f"e11/merged/{n}", stage / n) for n in ("vocab.json", "merges.txt") if n not in keep]
    print("downloading", [p[0].rsplit("/", 1)[1] for p in pairs], flush=True)
    api.download_bucket_files(BUCKET, [(s, str(d)) for s, d in pairs], raise_on_missing_files=True)
    for n in keep:
        assert (stage / n).stat().st_size == files[n].size, n

    from transformers import AutoConfig, AutoTokenizer
    cfg = AutoConfig.from_pretrained(stage)
    tok = AutoTokenizer.from_pretrained(stage)
    text = tok.apply_chat_template([{"role": "user", "content": "hi"}], tokenize=False, add_generation_prompt=True,
                                   enable_thinking=False)
    assert "<think>\n\n</think>" in text, text[-200:]
    with open(stage / "model.safetensors", "rb") as fh:
        header = json.loads(fh.read(struct.unpack("<Q", fh.read(8))[0]))
    dtypes = sorted({v["dtype"] for k, v in header.items() if k != "__metadata__"})
    n_tensors = sum(1 for k in header if k != "__metadata__")
    print("model folder:", sorted(p.name for p in stage.iterdir()), cfg.architectures, n_tensors, "tensors", dtypes,
          flush=True)

    small = [p for p in sorted(stage.iterdir()) if p.name != "model.safetensors"]
    api.batch_bucket_files(BUCKET, add=[(str(p), f"{dst}/{p.name}") for p in small],
                           copy=[("bucket", BUCKET, files["model.safetensors"].xet_hash, f"{dst}/model.safetensors")])
    got = {f.path.rsplit("/", 1)[1]: f for f in api.list_bucket_tree(BUCKET, prefix=dst + "/", recursive=True)
           if getattr(f, "size", None) is not None}
    assert got["model.safetensors"].xet_hash == files["model.safetensors"].xet_hash
    assert all(got[p.name].size == p.stat().st_size for p in small)
    print("copied to", dst, ":", sorted(got), flush=True)

    api.upload_folder(repo_id=a.repo, folder_path=str(stage), commit_message=f"GRPO model from {src}")
    info = api.model_info(a.repo, files_metadata=True)
    print("pushed to", a.repo, ":", sorted((s.rfilename, s.size) for s in info.siblings), flush=True)
    api.batch_bucket_files(BUCKET, add=[(b"", f"flags/{a.flag}")])
    print("flag", f"flags/{a.flag}")


if __name__ == "__main__":
    main()
