from __future__ import annotations

import json
from pathlib import Path

from distill_llm.pipeline import Pipeline


def test_pipeline_ingest_curate_export_train_eval_report(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DISTILL_MOCK_PROVIDER", "1")
    records = [
        {
            "model": "gpt-4o",
            "messages": [
                {"role": "user", "content": "Help with billing export"},
                {"role": "assistant", "content": "Open billing and export CSV."},
            ],
        },
        {
            "model": "gpt-4o",
            "messages": [
                {"role": "user", "content": "Help with billing export"},
                {"role": "assistant", "content": "Open billing and export CSV."},
            ],
        },
        {
            "model": "gpt-4o-mini",
            "messages": [
                {"role": "user", "content": "Email sam@example.com about SAML setup"},
                {"role": "assistant", "content": "Use the admin SAML settings and redact email."},
            ],
        },
    ]
    log = tmp_path / "logs.jsonl"
    log.write_text("\n".join(json.dumps(item) for item in records), encoding="utf-8")
    pipeline = Pipeline()
    assert "ingested 2 conversations" in pipeline.ingest(str(log), "openai")
    output = pipeline.curate(scrub_pii=True, min_score=0.2)
    assert "kept" in output
    assert "wrote" in pipeline.export("openai", "exports")
    train_output = pipeline.train("openai", model="gpt-4o-mini")
    assert "fine-tuned model" in train_output
    eval_output, failed = pipeline.evaluate("gpt-4o")
    assert not failed
    assert "ft-model win" in eval_output
    assert pipeline.report(html="report.html") == ["wrote report.html"]
    assert (tmp_path / "report.html").exists()
