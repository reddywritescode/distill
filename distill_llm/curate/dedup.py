from __future__ import annotations

import json
import re
from typing import Any


def canonical_text(messages: list[dict[str, Any]]) -> str:
    return " ".join(str(message.get("content", "")) for message in messages).lower()


def exact_key(messages: list[dict[str, Any]]) -> str:
    return json.dumps(messages, sort_keys=True, separators=(",", ":"))


def shingles(text: str, size: int = 5) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    if len(words) <= size:
        return {" ".join(words)} if words else set()
    return {" ".join(words[index : index + size]) for index in range(len(words) - size + 1)}


def similarity(left: str, right: str) -> float:
    a = shingles(left)
    b = shingles(right)
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def is_near_duplicate(text: str, accepted_texts: list[str], threshold: float = 0.9) -> bool:
    return any(similarity(text, previous) >= threshold for previous in accepted_texts)
