from __future__ import annotations

from pathlib import Path

import yaml

from distill_llm.store import Store


def generate_unsloth_config(store: Store, base: str, output_dir: str = "./models") -> Path:
    train_count = len(store.kept_examples("train")) or int(store.get_meta("train_count", 0))
    if train_count <= 0:
        raise RuntimeError("no curated dataset found")
    config = {
        "base_model": base,
        "train_file": "./exports/train.openai.jsonl",
        "val_file": "./exports/val.openai.jsonl",
        "output_dir": output_dir,
        "load_in_4bit": True,
        "max_seq_length": 4096,
        "lora_rank": 16,
        "learning_rate": 2e-4,
        "examples": train_count,
    }
    path = Path("unsloth_config.yaml")
    path.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
    return path
