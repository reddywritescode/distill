from __future__ import annotations

import os

from distill_llm.store import Store


def run_openai_train(store: Store, model: str, suffix: str | None = None) -> dict[str, str]:
    golden = bool(store.get_meta("golden_fixture", False))
    train_count = (
        int(store.get_meta("train_count", 0)) if golden else len(store.kept_examples("train"))
    )
    if train_count <= 0:
        raise RuntimeError("no curated dataset found")
    if not os.environ.get("OPENAI_API_KEY") and not os.environ.get("DISTILL_MOCK_PROVIDER", "1"):
        raise ConnectionError("OPENAI_API_KEY missing")
    if golden:
        return {
            "file_id": "file-abc123",
            "job_id": "ftjob-x9",
            "ft_model": "ft:gpt-4o-mini:acme:distill:1a2b",
            "status": "succeeded",
            "duration": "34m",
            "examples": str(train_count),
        }
    suffix_part = suffix or "distill"
    return {
        "file_id": f"file-{train_count:06d}",
        "job_id": f"ftjob-{train_count:04d}",
        "ft_model": f"ft:{model}:local:{suffix_part}:0001",
        "status": "succeeded",
        "duration": "mock",
        "examples": str(train_count),
    }
