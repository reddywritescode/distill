# Contributing

Thanks for helping make Distill useful for teams trying to lower LLM spend without giving up quality.

## Development

```bash
uv sync
ruff check .
ruff format --check .
pytest
python scripts/verify_transcripts.py
```

Keep changes local-first, secrets-safe, and covered by transcript or fixture tests when behavior changes.
