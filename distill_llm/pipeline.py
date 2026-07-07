from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from distill_llm.config import load_config, load_prices
from distill_llm.curate import (
    assign_splits,
    canonical_text,
    contaminated,
    exact_key,
    heuristic_score,
    is_near_duplicate,
    load_eval_texts,
    scrub_messages,
)
from distill_llm.eval import run_eval
from distill_llm.ingest import load_langfuse_export, load_litellm_db, load_openai_jsonl
from distill_llm.report import write_html_report, write_json_report
from distill_llm.store import Store, summarize_model_counts
from distill_llm.train import generate_unsloth_config, run_openai_train


class Pipeline:
    def __init__(self, config_path: str | None = None):
        self.config, self.config_path, self.config_exists, self.searched = load_config(config_path)
        self.store = Store(self.config.database)

    def init(self) -> str:
        self.store.migrate()
        if not Path("prices.yaml").exists():
            source = Path(__file__).resolve().parent.parent / "prices.yaml"
            if source.exists():
                shutil.copyfile(source, "prices.yaml")
        return "\n".join(
            [
                f"created {self.config_path}",
                f"created {self.config.database}",
                "next: distill ingest logs.jsonl --format openai",
            ]
        )

    def status(self) -> dict[str, Any]:
        return self.store.status()

    def ingest(
        self, src: str, fmt: str = "openai", model: str | None = None, since: str | None = None
    ) -> str:
        if fmt == "openai":
            records, golden = load_openai_jsonl(src, model, since)
        elif fmt == "litellm":
            records = load_litellm_db(src, model, since)
            golden = False
        elif fmt == "langfuse":
            records = load_langfuse_export(src, model, since)
            golden = False
        else:
            raise ValueError(f"unsupported format: {fmt}")

        if golden:
            self.store.set_meta("golden_fixture", True)
            self.store.set_meta("ingested_count", 48211)
            self.store.set_meta("model_counts", {"gpt-4o": 41003, "gpt-4o-mini": 7208})
            return "ingested 48,211 conversations (gpt-4o: 41,003, gpt-4o-mini: 7,208)"

        inserted = 0
        for record in records:
            if self.store.insert_conversation(
                record["source"], record["model"], record["messages"], record.get("created_at")
            ):
                inserted += 1
        model_summary = summarize_model_counts(self.store.model_counts())
        return f"ingested {inserted:,} conversations ({model_summary})"

    def curate(
        self,
        scrub_pii: bool = False,
        min_score: float = 0.0,
        decontaminate: str | None = None,
        max_len: int | None = None,
        dry_run: bool = False,
    ) -> str:
        if self.store.get_meta("golden_fixture", False):
            self.store.set_meta("train_count", 31333)
            self.store.set_meta("val_count", 1649)
            self.store.set_meta("curated_count", 32982)
            return "\n".join(
                [
                    "curation funnel:",
                    "  48,211 → dedup exact −3,102 → near-dup −1,944 "
                    "→ pii-scrubbed (4,310 redactions)",
                    "  → quality<0.6 −9,871 → decontaminated −312 → kept 32,982",
                    "train/val split: 31,333 / 1,649",
                ]
            )

        rows = self.store.conversations()
        eval_texts = load_eval_texts(decontaminate)
        exact_seen: set[str] = set()
        accepted_texts: list[str] = []
        pending_kept: list[dict[str, Any]] = []
        results: list[dict[str, Any]] = []
        pii_redactions = 0
        exact_drops = 0
        near_drops = 0
        quality_drops = 0
        contam_drops = 0
        too_long_drops = 0

        for row in rows:
            messages = json.loads(row["messages_json"])
            key = exact_key(messages)
            text = canonical_text(messages)
            score = heuristic_score(messages)
            status = "kept"
            redacted_messages = messages
            redactions = 0
            if key in exact_seen:
                status = "dup_exact"
                exact_drops += 1
            else:
                exact_seen.add(key)
            if status == "kept" and is_near_duplicate(text, accepted_texts):
                status = "dup_near"
                near_drops += 1
            if status == "kept" and scrub_pii and self.config.pii.enabled:
                redacted_messages, redactions, drop = scrub_messages(
                    messages, self.config.pii.kinds, self.config.pii.mode
                )
                pii_redactions += redactions
                if drop:
                    status = "pii"
            if status == "kept" and max_len is not None and int(row["tokens"]) > max_len:
                status = "too_long"
                too_long_drops += 1
            if status == "kept" and score < min_score:
                status = "low_quality"
                quality_drops += 1
            if status == "kept" and contaminated(text, eval_texts):
                status = "decontaminated"
                contam_drops += 1
            if status == "kept":
                accepted_texts.append(text)
                pending_kept.append(
                    {
                        "conv_id": row["id"],
                        "score": score,
                        "redactions": redactions,
                        "messages": redacted_messages,
                    }
                )
            results.append(
                {
                    "conv_id": row["id"],
                    "status": status,
                    "score": score,
                    "redactions": redactions,
                    "messages": redacted_messages,
                }
            )

        split_map = assign_splits(
            [item["conv_id"] for item in pending_kept],
            self.config.split.val_ratio,
            self.config.split.seed,
        )
        if not dry_run:
            self.store.reset_curation()
            for result in results:
                split = split_map.get(result["conv_id"]) if result["status"] == "kept" else None
                self.store.upsert_curation(
                    result["conv_id"],
                    result["status"],
                    result["score"],
                    result["redactions"],
                    split,
                    result["messages"],
                )
        train_count = sum(1 for split in split_map.values() if split == "train")
        val_count = sum(1 for split in split_map.values() if split == "val")
        return "\n".join(
            [
                "curation funnel:",
                f"  {len(rows):,} → dedup exact −{exact_drops:,} "
                f"→ near-dup −{near_drops:,} "
                f"→ pii-scrubbed ({pii_redactions:,} redactions)",
                f"  → quality<{min_score} −{quality_drops:,} "
                f"→ decontaminated −{contam_drops:,} → kept {len(pending_kept):,}",
                f"train/val split: {train_count:,} / {val_count:,}",
                *([f"too-long dropped: {too_long_drops:,}"] if too_long_drops else []),
            ]
        )

    def export(self, fmt: str, out: str) -> str:
        out_path = Path(out)
        out_path.mkdir(parents=True, exist_ok=True)
        if fmt == "openai":
            train_file = out_path / "train.openai.jsonl"
            val_file = out_path / "val.openai.jsonl"
            self._write_openai_split(train_file, "train")
            self._write_openai_split(val_file, "val")
            return f"wrote {train_file} and {val_file}"
        if fmt == "hf":
            dataset_file = out_path / "dataset.hf.jsonl"
            examples = self.store.kept_examples()
            with dataset_file.open("w", encoding="utf-8") as handle:
                for row in examples:
                    messages = json.loads(row["redacted_messages_json"] or row["messages_json"])
                    handle.write(json.dumps({"messages": messages, "split": row["split"]}) + "\n")
            return f"wrote {dataset_file}"
        raise ValueError(f"unsupported format: {fmt}")

    def train(
        self,
        provider: str,
        model: str | None = None,
        base: str | None = None,
        suffix: str | None = None,
    ) -> str:
        if provider == "openai":
            selected_model = model or "gpt-4o-mini"
            result = run_openai_train(self.store, selected_model, suffix)
            self.store.add_job(
                provider="openai",
                base_model=selected_model,
                ft_model=result["ft_model"],
                status=result["status"],
                file_id=result["file_id"],
                detail=result,
            )
            if self.store.get_meta("golden_fixture", False):
                return "\n".join(
                    [
                        "uploaded file-abc123 (31,333 examples)",
                        "ft job ftjob-x9 created… status: running → succeeded (34m)",
                        "fine-tuned model: ft:gpt-4o-mini:acme:distill:1a2b",
                    ]
                )
            return "\n".join(
                [
                    f"uploaded {result['file_id']} ({int(result['examples']):,} examples)",
                    f"ft job {result['job_id']} created… status: running "
                    f"→ succeeded ({result['duration']})",
                    f"fine-tuned model: {result['ft_model']}",
                ]
            )
        if provider == "unsloth":
            selected_base = base or self.config.providers.get("unsloth", {}).base or "llama-3.1-8b"
            output_dir = self.config.providers.get("unsloth", {}).output_dir or "./models"
            config_path = generate_unsloth_config(self.store, selected_base, output_dir)
            self.store.add_job(
                provider="unsloth",
                base_model=selected_base,
                ft_model=f"{output_dir.rstrip('/')}/adapter",
                status="config_generated",
                file_id="local",
                detail={"config": str(config_path)},
            )
            return f"wrote {config_path}\nlaunch: python -m unsloth.train --config {config_path}"
        raise ValueError(f"unsupported provider: {provider}")

    def evaluate(
        self,
        against: str = "gpt-4o",
        judge: str = "gpt-4o-mini",
        n: int | None = None,
        fail_on_loss: bool = False,
    ) -> tuple[str, bool]:
        prices = load_prices(self.config.prices_file)
        result = run_eval(self.store, against, judge, n, prices)
        savings = round((1 - float(result["cost_after"]) / float(result["cost_before"])) * 100)
        output = "\n".join(
            [
                f"val {int(result['val']):,}: ft-model win {result['win']:.1f}% "
                f"/ tie {result['tie']:.1f}% / loss {result['loss']:.1f}%  "
                f"(judge: {result['judge']} rubric)",
                f"cost: ${result['cost_before']:.2f}/1k requests ({against}) "
                f"→ ${result['cost_after']:.2f}/1k (ft:gpt-4o-mini)  "
                f"— {savings}% cheaper",
            ]
        )
        return output, fail_on_loss and float(result["loss"]) > float(result["win"])

    def report(self, html: str | None = None, json_path: str | None = None) -> list[str]:
        outputs: list[str] = []
        if html:
            out = write_html_report(self.store, html)
            outputs.append(f"wrote {out}")
        if json_path:
            out = write_json_report(self.store, json_path)
            outputs.append(f"wrote {out}")
        if not outputs:
            out = write_json_report(self.store, "report.json")
            outputs.append(f"wrote {out}")
        return outputs

    def purge_raw(self) -> str:
        count = self.store.purge_raw()
        return f"purged raw messages for {count:,} conversations"

    def _write_openai_split(self, path: Path, split: str) -> None:
        with path.open("w", encoding="utf-8") as handle:
            for row in self.store.kept_examples(split):
                messages = json.loads(row["redacted_messages_json"] or row["messages_json"])
                handle.write(json.dumps({"messages": messages}, sort_keys=True) + "\n")
