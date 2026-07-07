# 45-second demo

1. Ingest production logs with `distill ingest logs.jsonl --format openai`.
2. Curate with PII scrub and eval decontamination.
3. Run the mocked OpenAI FT driver or generate an unsloth config.
4. Evaluate against `gpt-4o`.
5. Show the report: 61.2% wins and 93% lower projected cost.

## First comment

I built Distill because a lot of teams have months of LLM traces but no simple, self-hosted way to turn
those traces into a curated fine-tuning dataset and a dollars-and-quality decision.
