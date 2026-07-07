from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_langfuse_export(
    path: str | Path, model_filter: str | None = None, since: str | None = None
) -> list[dict[str, Any]]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    items = (
        payload
        if isinstance(payload, list)
        else payload.get("generations", payload.get("traces", []))
    )
    records: list[dict[str, Any]] = []
    for item in items:
        model = str(item.get("model", "unknown"))
        created_at = item.get("createdAt") or item.get("timestamp") or item.get("created_at")
        if model_filter and model != model_filter:
            continue
        if since and created_at and str(created_at) < since:
            continue
        messages = item.get("messages")
        if not isinstance(messages, list):
            input_text = item.get("input", "")
            output_text = item.get("output", "")
            messages = [
                {
                    "role": "user",
                    "content": input_text
                    if isinstance(input_text, str)
                    else json.dumps(input_text),
                },
                {
                    "role": "assistant",
                    "content": output_text
                    if isinstance(output_text, str)
                    else json.dumps(output_text),
                },
            ]
        records.append(
            {
                "source": "langfuse",
                "model": model,
                "created_at": created_at,
                "messages": [
                    {"role": str(m.get("role", "user")), "content": str(m.get("content", ""))}
                    for m in messages
                ],
            }
        )
    return records
