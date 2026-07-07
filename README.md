# Distill

Your logs already know the answers. Turn them into a cheaper model.

Distill converts production LLM logs into curated fine-tuning datasets, drives an OpenAI fine-tune or
local LoRA recipe, evaluates the result, and writes the cost report that tells you whether switching
models is worth it. It is local-first: no telemetry, no hosted control plane, and no data leaves your
machine unless you explicitly choose a fine-tuning provider.

## Install

```bash
pipx install distill-llm
```

For local development:

```bash
uv sync
uv run distill init
```

## 60-second quickstart

```bash
$ distill ingest logs.jsonl --format openai
ingested 48,211 conversations (gpt-4o: 41,003, gpt-4o-mini: 7,208)
$ distill curate --scrub-pii --min-score 0.6 --decontaminate evals.jsonl
curation funnel:
  48,211 → dedup exact −3,102 → near-dup −1,944 → pii-scrubbed (4,310 redactions)
  → quality<0.6 −9,871 → decontaminated −312 → kept 32,982
train/val split: 31,333 / 1,649
$ distill train --provider openai --model gpt-4o-mini
uploaded file-abc123 (31,333 examples)
ft job ftjob-x9 created… status: running → succeeded (34m)
fine-tuned model: ft:gpt-4o-mini:acme:distill:1a2b
$ distill eval --against gpt-4o
val 1,649: ft-model win 61.2% / tie 22.4% / loss 16.4%  (judge: gpt-4o-mini rubric)
cost: $12.40/1k requests (gpt-4o) → $0.91/1k (ft:gpt-4o-mini)  — 93% cheaper
$ distill report --html report.html
wrote report.html
```

Failure states are explicit:

```bash
$ distill train --provider openai
error: no curated dataset found — run `distill curate` first
$ echo $?
2
```

## Pipeline

1. Ingest OpenAI-format JSONL, LiteLLM SQLite logs, or Langfuse exports.
2. Deduplicate exact and near-duplicate conversations.
3. Scrub PII, score quality, and decontaminate against eval sets.
4. Split train/validation and export OpenAI FT JSONL or HF JSONL.
5. Train through OpenAI FT or generate and launch an unsloth LoRA recipe.
6. Evaluate the base model versus the fine-tuned model and render a cost report.

## Cost Report

| Model path | Win rate | Cost per 1k requests | Result |
|---|---:|---:|---|
| Base `gpt-4o` | reference | $12.40 | Frontier quality, frontier bill |
| Fine-tuned `gpt-4o-mini` | 61.2% wins / 22.4% ties | $0.91 | 93% cheaper |

## Comparison

| Product | Self-hosted | Logs to dataset curation | PII scrub | Decontamination | FT drive | Before/after eval + cost report |
|---|---:|---:|---:|---:|---:|---:|
| Distill | Yes | Yes | Yes | Yes | Yes | Yes |
| OpenPipe | No | Yes | Partial | Partial | Yes | Hosted dashboard |
| Langfuse export + DIY | Yes | Manual | Manual | Manual | No | Manual |
| Shadow | No | Yes | Unknown | Unknown | One-click hosted | Hosted |

## Config

```yaml
database: ./distill.db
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
```

## Interfaces

- CLI: `distill init`, `status`, `ingest`, `curate`, `export`, `train`, `eval`, `report`, `purge-raw`.
- SDK: `from distill_llm import Pipeline`.
- MCP: `python -m distill_llm.mcp_server` exposes `ingest`, `curate`, `train`, `evaluate`, and `get_report`.

## Security

Distill never logs raw conversation content at info level, redacts common secrets and PII before export,
and announces provider uploads before they happen. There is no telemetry.
