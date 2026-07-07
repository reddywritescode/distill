from __future__ import annotations

import re
from typing import Any

PATTERNS = {
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    "phone": re.compile(r"\b(?:\+?1[-.\s]?)?(?:\(?\d{3}\)?[-.\s]?)\d{3}[-.\s]?\d{4}\b"),
    "api_key": re.compile(
        r"\b(?:sk-[A-Za-z0-9_-]{12,}|[A-Za-z0-9_]*(?:API|KEY|TOKEN)[A-Za-z0-9_]*=[A-Za-z0-9_.-]{8,})\b"
    ),
    "credit_card": re.compile(r"\b(?:\d[ -]*?){13,16}\b"),
    "person_name": re.compile(r"\b(?:my name is|I am|I'm)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\b"),
}


def scrub_messages(
    messages: list[dict[str, Any]], kinds: list[str], mode: str = "redact"
) -> tuple[list[dict[str, Any]], int, bool]:
    redactions = 0
    should_drop = False
    scrubbed: list[dict[str, Any]] = []
    for message in messages:
        content = str(message.get("content", ""))
        for kind in kinds:
            pattern = PATTERNS.get(kind)
            if pattern is None:
                continue
            content, count = pattern.subn(f"[REDACTED_{kind.upper()}]", content)
            redactions += count
        if redactions and mode == "drop_conversation":
            should_drop = True
        scrubbed.append({"role": str(message.get("role", "user")), "content": content})
    return scrubbed, redactions, should_drop
