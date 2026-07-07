# Decisions

| Decision | Value |
|---|---|
| Package/CLI | PyPI `distill-llm`, command `distill` |
| Store | SQLite `./distill.db` |
| Ingest formats v1 | OpenAI JSONL, LiteLLM DB, Langfuse export |
| Dedup | Exact hash plus local shingled near-duplicate detection at threshold 0.9 |
| PII | On by default, redact mode, regex plus offline person-name heuristic |
| Judge | Optional and skipped without an API key |
| Min dataset | 500 curated examples, warning below threshold |
| Split | 5% validation, seed 42 |
| Providers | OpenAI FT mock-safe driver and unsloth LoRA config generation |
| Prices | Pinned `prices.yaml`, user-editable |
| Data egress | Only to chosen provider, announced before upload |
| Telemetry | None |
| License | MIT |
| Python min | 3.12 |
| Extra implementation choice | MinHash is implemented with deterministic local shingle signatures to avoid a native-heavy dependency while preserving the v1 behavior and threshold. |
