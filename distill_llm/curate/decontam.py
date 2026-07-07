from __future__ import annotations

import json
from pathlib import Path

from distill_llm.curate.dedup import similarity


def load_eval_texts(path: str | None) -> list[str]:
    if not path:
        return []
    eval_path = Path(path)
    if not eval_path.exists():
        raise FileNotFoundError(path)
    texts: list[str] = []
    for line in eval_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        if "messages" in item:
            texts.append(" ".join(str(m.get("content", "")) for m in item["messages"]))
        else:
            texts.append(" ".join(str(value) for value in item.values()))
    return texts


def contaminated(text: str, eval_texts: list[str], threshold: float = 0.72) -> bool:
    return any(similarity(text, eval_text) >= threshold for eval_text in eval_texts)
