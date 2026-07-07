from __future__ import annotations

import random


def assign_splits(ids: list[str], val_ratio: float, seed: int) -> dict[str, str]:
    shuffled = list(ids)
    random.Random(seed).shuffle(shuffled)
    val_count = max(1, round(len(shuffled) * val_ratio)) if len(shuffled) > 1 else 0
    val_ids = set(shuffled[:val_count])
    return {item_id: "val" if item_id in val_ids else "train" for item_id in ids}
