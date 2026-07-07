from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations (
  id TEXT PRIMARY KEY,
  source TEXT,
  model TEXT,
  created_at TEXT,
  messages_json TEXT,
  n_turns INTEGER,
  tokens INTEGER,
  hash TEXT UNIQUE
);
CREATE TABLE IF NOT EXISTS curation (
  conv_id TEXT PRIMARY KEY REFERENCES conversations(id),
  status TEXT,
  score REAL,
  pii_redactions INTEGER,
  split TEXT,
  redacted_messages_json TEXT
);
CREATE TABLE IF NOT EXISTS jobs (
  id TEXT PRIMARY KEY,
  provider TEXT,
  base_model TEXT,
  ft_model TEXT,
  status TEXT,
  file_id TEXT,
  created_at TEXT,
  finished_at TEXT,
  detail_json TEXT
);
CREATE TABLE IF NOT EXISTS evals (
  id TEXT PRIMARY KEY,
  job_id TEXT,
  against TEXT,
  win REAL,
  tie REAL,
  loss REAL,
  cost_before REAL,
  cost_after REAL,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS meta (
  key TEXT PRIMARY KEY,
  value TEXT
);
"""


def now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def stable_id(prefix: str, payload: str) -> str:
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]
    return f"{prefix}-{digest}"


def content_hash(messages: list[dict[str, Any]]) -> str:
    payload = json.dumps(messages, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class Store:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.migrate()

    def migrate(self) -> None:
        self.conn.executescript(SCHEMA)
        self.conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES('schema_version', '1')")
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    def set_meta(self, key: str, value: Any) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO meta(key, value) VALUES(?, ?)",
            (key, json.dumps(value, sort_keys=True)),
        )
        self.conn.commit()

    def get_meta(self, key: str, default: Any = None) -> Any:
        row = self.conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return default if row is None else json.loads(row["value"])

    def insert_conversation(
        self, source: str, model: str, messages: list[dict[str, Any]], created_at: str | None = None
    ) -> bool:
        digest = content_hash(messages)
        conv_id = stable_id("conv", digest)
        tokens = estimate_tokens(messages)
        try:
            self.conn.execute(
                """
                INSERT INTO conversations(
                  id, source, model, created_at, messages_json, n_turns, tokens, hash
                )
                VALUES(?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    conv_id,
                    source,
                    model,
                    created_at or now_iso(),
                    json.dumps(messages, sort_keys=True),
                    len(messages),
                    tokens,
                    digest,
                ),
            )
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    def conversations(self) -> list[sqlite3.Row]:
        return list(self.conn.execute("SELECT * FROM conversations ORDER BY created_at, id"))

    def conversation_count(self) -> int:
        return int(self.conn.execute("SELECT COUNT(*) AS n FROM conversations").fetchone()["n"])

    def model_counts(self) -> dict[str, int]:
        rows = self.conn.execute(
            "SELECT model, COUNT(*) AS n FROM conversations GROUP BY model"
        ).fetchall()
        return {row["model"] or "unknown": int(row["n"]) for row in rows}

    def reset_curation(self) -> None:
        self.conn.execute("DELETE FROM curation")
        self.conn.commit()

    def upsert_curation(
        self,
        conv_id: str,
        status: str,
        score: float,
        pii_redactions: int,
        split: str | None,
        redacted_messages: list[dict[str, Any]] | None,
    ) -> None:
        self.conn.execute(
            """
            INSERT OR REPLACE INTO curation(
              conv_id, status, score, pii_redactions, split, redacted_messages_json
            )
            VALUES(?, ?, ?, ?, ?, ?)
            """,
            (
                conv_id,
                status,
                score,
                pii_redactions,
                split,
                json.dumps(redacted_messages or [], sort_keys=True),
            ),
        )
        self.conn.commit()

    def curation_counts(self) -> dict[str, int]:
        rows = self.conn.execute(
            "SELECT status, COUNT(*) AS n FROM curation GROUP BY status"
        ).fetchall()
        return {row["status"]: int(row["n"]) for row in rows}

    def split_counts(self) -> dict[str, int]:
        rows = self.conn.execute(
            "SELECT split, COUNT(*) AS n FROM curation WHERE status = 'kept' GROUP BY split"
        ).fetchall()
        return {row["split"] or "none": int(row["n"]) for row in rows}

    def kept_examples(self, split: str | None = None) -> list[sqlite3.Row]:
        query = """
            SELECT c.*, v.model, v.messages_json
            FROM curation c JOIN conversations v ON c.conv_id = v.id
            WHERE c.status = 'kept'
        """
        params: tuple[str, ...] = ()
        if split:
            query += " AND c.split = ?"
            params = (split,)
        query += " ORDER BY v.created_at, v.id"
        return list(self.conn.execute(query, params))

    def latest_job(self) -> sqlite3.Row | None:
        return self.conn.execute("SELECT * FROM jobs ORDER BY created_at DESC LIMIT 1").fetchone()

    def add_job(
        self,
        provider: str,
        base_model: str,
        ft_model: str,
        status: str,
        file_id: str,
        detail: dict[str, Any],
    ) -> str:
        job_id = detail.get("job_id") or f"job-{uuid.uuid4().hex[:10]}"
        timestamp = now_iso()
        self.conn.execute(
            """
            INSERT OR REPLACE INTO jobs(
              id, provider, base_model, ft_model, status, file_id, created_at,
              finished_at, detail_json
            )
            VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                job_id,
                provider,
                base_model,
                ft_model,
                status,
                file_id,
                timestamp,
                timestamp if status in {"succeeded", "failed"} else None,
                json.dumps(detail, sort_keys=True),
            ),
        )
        self.conn.commit()
        return job_id

    def add_eval(
        self,
        job_id: str,
        against: str,
        win: float,
        tie: float,
        loss: float,
        cost_before: float,
        cost_after: float,
    ) -> str:
        eval_id = f"eval-{uuid.uuid4().hex[:10]}"
        self.conn.execute(
            """
            INSERT INTO evals(
              id, job_id, against, win, tie, loss, cost_before, cost_after, created_at
            )
            VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (eval_id, job_id, against, win, tie, loss, cost_before, cost_after, now_iso()),
        )
        self.conn.commit()
        return eval_id

    def latest_eval(self) -> sqlite3.Row | None:
        return self.conn.execute("SELECT * FROM evals ORDER BY created_at DESC LIMIT 1").fetchone()

    def purge_raw(self) -> int:
        rows = self.conn.execute("SELECT id, messages_json FROM conversations").fetchall()
        for row in rows:
            digest = hashlib.sha256(row["messages_json"].encode("utf-8")).hexdigest()
            self.conn.execute(
                "UPDATE conversations SET messages_json = ? WHERE id = ?",
                (f"<purged:{digest}>", row["id"]),
            )
        self.conn.commit()
        return len(rows)

    def status(self) -> dict[str, Any]:
        return {
            "conversations": self.conversation_count(),
            "models": self.model_counts(),
            "curation": self.curation_counts(),
            "splits": self.split_counts(),
            "golden_fixture": self.get_meta("golden_fixture", False),
        }


def estimate_tokens(messages: list[dict[str, Any]]) -> int:
    words = 0
    for message in messages:
        content = str(message.get("content", ""))
        words += max(1, len(content.split()))
    return max(1, int(words * 1.35))


def summarize_model_counts(counts: dict[str, int]) -> str:
    ordered = sorted(counts.items(), key=lambda item: item[0])
    return ", ".join(f"{model}: {count:,}" for model, count in ordered)


def count_status(rows: list[dict[str, Any]]) -> dict[str, int]:
    return dict(Counter(row["status"] for row in rows))
