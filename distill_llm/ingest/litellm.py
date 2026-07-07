from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any


def load_litellm_db(
    path: str | Path, model_filter: str | None = None, since: str | None = None
) -> list[dict[str, Any]]:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    table = _first_table(conn)
    rows = conn.execute(f"SELECT * FROM {table}").fetchall()
    records: list[dict[str, Any]] = []
    for row in rows:
        data = dict(row)
        model = str(data.get("model") or data.get("model_id") or "unknown")
        created_at = data.get("created_at") or data.get("startTime") or data.get("timestamp")
        if model_filter and model != model_filter:
            continue
        if since and created_at and str(created_at) < since:
            continue
        messages = _messages_from_row(data)
        records.append(
            {"source": "litellm", "model": model, "created_at": created_at, "messages": messages}
        )
    conn.close()
    return records


def _first_table(conn: sqlite3.Connection) -> str:
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name LIMIT 1"
    ).fetchone()
    if row is None:
        raise ValueError("litellm database has no tables")
    return row["name"]


def _messages_from_row(data: dict[str, Any]) -> list[dict[str, str]]:
    for key in ("messages", "request", "request_json"):
        raw = data.get(key)
        if not raw:
            continue
        try:
            parsed = json.loads(raw) if isinstance(raw, str) else raw
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict):
            parsed = parsed.get("messages")
        if isinstance(parsed, list):
            return [
                {"role": str(m.get("role", "user")), "content": str(m.get("content", ""))}
                for m in parsed
            ]
    return [
        {"role": "user", "content": str(data.get("prompt", ""))},
        {"role": "assistant", "content": str(data.get("completion", data.get("response", "")))},
    ]
