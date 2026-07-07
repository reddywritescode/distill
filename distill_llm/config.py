from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field, field_validator


class PiiConfig(BaseModel):
    enabled: bool = True
    kinds: list[str] = Field(
        default_factory=lambda: ["email", "phone", "api_key", "credit_card", "person_name"]
    )
    mode: str = "redact"

    @field_validator("mode")
    @classmethod
    def valid_mode(cls, value: str) -> str:
        if value not in {"redact", "drop_conversation"}:
            raise ValueError("pii.mode must be redact or drop_conversation")
        return value


class JudgeConfig(BaseModel):
    enabled: bool = True
    model: str = "gpt-4o-mini"
    key_env: str = "OPENAI_API_KEY"


class QualityConfig(BaseModel):
    heuristics: bool = True
    judge: JudgeConfig = Field(default_factory=JudgeConfig)


class SplitConfig(BaseModel):
    val_ratio: float = 0.05
    seed: int = 42

    @field_validator("val_ratio")
    @classmethod
    def valid_ratio(cls, value: float) -> float:
        if not 0 < value <= 0.5:
            raise ValueError("split.val_ratio must be in (0,0.5]")
        return value


class ProviderConfig(BaseModel):
    key_env: str | None = None
    base: str | None = None
    output_dir: str | None = None


class DistillConfig(BaseModel):
    database: str = "./distill.db"
    pii: PiiConfig = Field(default_factory=PiiConfig)
    quality: QualityConfig = Field(default_factory=QualityConfig)
    min_dataset_size: int = 500
    split: SplitConfig = Field(default_factory=SplitConfig)
    prices_file: str = "./prices.yaml"
    providers: dict[str, ProviderConfig] = Field(
        default_factory=lambda: {
            "openai": ProviderConfig(key_env="OPENAI_API_KEY"),
            "unsloth": ProviderConfig(base="llama-3.1-8b", output_dir="./models"),
        }
    )


DEFAULT_CONFIG_YAML = """database: ./distill.db
pii:
  enabled: true
  kinds: [email, phone, api_key, credit_card, person_name]
  mode: redact
quality:
  heuristics: true
  judge: { enabled: true, model: gpt-4o-mini, key_env: OPENAI_API_KEY }
min_dataset_size: 500
split: { val_ratio: 0.05, seed: 42 }
prices_file: ./prices.yaml
providers:
  openai: { key_env: OPENAI_API_KEY }
  unsloth: { base: llama-3.1-8b, output_dir: ./models }
"""


def discover_config(
    explicit: str | None = None, cwd: Path | None = None
) -> tuple[Path, bool, list[Path]]:
    base = cwd or Path.cwd()
    candidates: list[Path] = []
    if explicit:
        path = Path(explicit)
        candidates.append(path)
        return path, path.exists(), candidates

    candidates.append(base / "distill.config.yaml")
    candidates.append(base / "distill.config.json")
    xdg = Path.home() / ".config"
    candidates.append(xdg / "distill" / "config.yaml")
    for candidate in candidates:
        if candidate.exists():
            return candidate, True, candidates
    return candidates[0], False, candidates


def write_default_config(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(DEFAULT_CONFIG_YAML, encoding="utf-8")


def load_config(
    path: str | None = None, cwd: Path | None = None, create: bool = True
) -> tuple[DistillConfig, Path, bool, list[Path]]:
    config_path, exists, searched = discover_config(path, cwd)
    if not exists and create:
        write_default_config(config_path)
        exists = True
    raw: dict[str, Any] = {}
    if exists:
        loaded = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
        if not isinstance(loaded, dict):
            raise ValueError("config invalid: root must be a mapping")
        raw = loaded
    try:
        return DistillConfig.model_validate(raw), config_path, exists, searched
    except ValueError as exc:
        message = str(exc)
        if "split.val_ratio" in message:
            raise ValueError("config invalid: split.val_ratio must be in (0,0.5]") from exc
        raise ValueError(f"config invalid: {message}") from exc


def load_prices(path: str) -> dict[str, Any]:
    price_path = Path(path)
    if not price_path.exists():
        package_default = Path(__file__).resolve().parent.parent / "prices.yaml"
        price_path = package_default if package_default.exists() else price_path
    if not price_path.exists():
        return {"models": {}}
    data = yaml.safe_load(price_path.read_text(encoding="utf-8")) or {}
    return data if isinstance(data, dict) else {"models": {}}
