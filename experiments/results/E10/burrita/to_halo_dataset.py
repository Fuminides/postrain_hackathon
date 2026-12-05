"""Turn export-sft's JSONL files into a `save_to_disk` DatasetDict that Halo SFT reads with our
split kept: `train` from sft_train.jsonl and `test` (Halo's eval split) from sft_val.jsonl.
Halo re-splits a single file by `test_size`, so this is how `val` stays the eval set (E11).
Run it inside the Halo image so the `datasets` version matches the trainer's.
Usage: python to_halo_dataset.py <export-sft dir> <out dir>"""
import sys

from datasets import load_dataset

src, out = sys.argv[1], sys.argv[2]
d = load_dataset("json", data_files={"train": f"{src}/sft_train.jsonl", "test": f"{src}/sft_val.jsonl"})
d.save_to_disk(out)
print(d)
