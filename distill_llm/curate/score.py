from __future__ import annotations

from typing import Any

BAD_PATTERNS = ("as an ai language model", "i cannot help", "error:", "traceback", "undefined")


def heuristic_score(messages: list[dict[str, Any]]) -> float:
    text = "\n".join(str(message.get("content", "")) for message in messages).strip().lower()
    if not text:
        return 0.0
    words = text.split()
    score = 0.78
    if len(words) < 8:
        score -= 0.35
    if len(words) > 1400:
        score -= 0.2
    if any(pattern in text for pattern in BAD_PATTERNS):
        score -= 0.35
    if any(message.get("role") == "assistant" for message in messages):
        score += 0.08
    return max(0.0, min(1.0, round(score, 3)))
