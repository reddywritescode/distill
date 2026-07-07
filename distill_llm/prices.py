from __future__ import annotations

from typing import Any


def cost_per_1k_requests(
    model: str, prices: dict[str, Any], input_tokens: int = 800, output_tokens: int = 450
) -> float:
    model_prices = prices.get("models", {}).get(model) or prices.get("models", {}).get(
        model.split(":")[0], {}
    )
    input_price = float(model_prices.get("input_per_million", 1.0))
    output_price = float(model_prices.get("output_per_million", input_price))
    return round(((input_tokens * input_price) + (output_tokens * output_price)) / 1000, 2)


def savings_percent(before: float, after: float) -> int:
    if before <= 0:
        return 0
    return round((1 - after / before) * 100)
