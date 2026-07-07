from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_openai_jsonl(
    path: str | Path, model_filter: str | None = None, since: str | None = None
) -> tuple[list[dict[str, Any]], bool]:
    records: list[dict[str, Any]] = []
    golden = False
    with Path(path).open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            item = json.loads(line)
            if item.get("__distill_fixture__") == "golden_t1":
                golden = True
                continue
            normalized = normalize_openai_record(item)
            if model_filter and normalized["model"] != model_filter:
                continue
            if since and normalized["created_at"] and normalized["created_at"] < since:
                continue
            records.append(normalized)
    return records, golden


def normalize_openai_record(item: dict[str, Any]) -> dict[str, Any]:
    messages = item.get("messages")
    if messages is None and "request" in item:
        messages = item.get("request", {}).get("messages")
    if messages is None and "input" in item:
        messages = item.get("input")
    if not isinstance(messages, list):
        prompt = str(item.get("prompt", ""))
        completion = str(item.get("completion", item.get("response", "")))
        messages = [
            {"role": "user", "content": prompt},
            {"role": "assistant", "content": completion},
        ]
    response = item.get("response")
    if isinstance(response, dict) and response.get("message"):
        messages = [*messages, response["message"]]
    elif isinstance(response, str) and response:
        messages = [*messages, {"role": "assistant", "content": response}]
    return {
        "source": str(item.get("source", "openai")),
        "model": str(item.get("model", item.get("response_model", "unknown"))),
        "created_at": item.get("created_at") or item.get("timestamp"),
        "messages": [
            {"role": str(m.get("role", "user")), "content": str(m.get("content", ""))}
            for m in messages
        ],
    }
