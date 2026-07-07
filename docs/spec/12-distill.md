# Spec 12 — Distill

> Inherits `00-spec-conventions.md`. Slug: `distill`. Stack: Python 3.12.

---

## Section 1 — Product definition & competitive wedge

- **One-line pitch:** Your logs already know the answers. Turn them into a cheaper model.
- **Description:** A pipeline that converts production LLM logs (LiteLLM/OpenAI-format JSONL, Langfuse
  exports) into curated fine-tuning datasets — dedup, PII scrub, quality-score, decontaminate — then
  drives a fine-tune (OpenAI FT API or local LoRA via unsloth) and runs a before/after eval + cost
  report so you can swap an expensive model for your own small one.
- **Target user:** teams with high LLM bills and months of logged completions; ML-curious backend devs
  without a data-engineering team.
- **Wedge:** research found no direct logs→dataset→fine-tune→eval OSS pipeline; adjacent pieces exist
  (Langfuse export, OpenPipe hosted, unsloth for training). Wedge = the **glue as a product**,
  self-hosted, with the cost report as the hero artifact. Named honestly: cultural headwind is that
  most teams stopped fine-tuning; the counter is the bill (Oxlo 496u) and data gravity.
- **Dataset evidence:** Oxlo 496u/107c ("scale across AI models without scaling your bill"); Shadow
  366u ("your data into self-improving AI models, fine-tuning in one click" — hosted); TypingMind 450u
  (model-cost anxiety); Weavel 231u (prompt-optimization alternative validates the "improve from logs"
  behavior).

---

## Section 2 — v1 scope & non-goals

**Features:**
1. **Ingest** — Given a JSONL log file (OpenAI chat format), a LiteLLM DB URL, or a Langfuse export,
   When `distill ingest <src>`, Then conversations are normalized into a local dataset store.
2. **Curate** — dedup (exact + near-dup via MinHash), PII scrub (emails/phones/keys/names optional),
   quality scoring (heuristics + optional LLM-judge), eval-set decontamination (drop items similar to a
   provided eval set), filtering by score/length/date.
3. **Split + export** — train/val split; export OpenAI FT JSONL or HF datasets format.
4. **Train** — drive OpenAI fine-tune API (upload, create job, poll) or local LoRA via unsloth config
   generation + launch (single-GPU recipe).
5. **Evaluate** — run a held-out eval comparing base vs fine-tuned (exact/rubric/LLM-judge), plus a
   **cost report**: tokens × price before vs after.
6. **Report** — HTML/JSON: dataset stats, curation funnel, eval delta, projected savings.

**Non-goals:**
- Not a training framework (delegates to OpenAI FT / unsloth).
- No RLHF/DPO in v1 (SFT only; DPO seed issue).
- No hosted service, no data leaves the machine except to the chosen FT provider.
- No live traffic routing/AB (LiteLLM does that; we emit its config as a suggestion).

---

## Section 3 — Customer personas & all interaction flows

**Personas:** **Backend Bo** (has 6 months of LiteLLM logs, wants the bill down), **ML-lite Mia**
(wants a local LoRA without a data pipeline), **Agent** (can run the pipeline via MCP).

**Flows:**
- **F0 Install/first run:** `pipx install distill-llm` → `distill init` writes config + creates
  `./distill.db`; `distill status` shows empty.
- **F1 Ingest:** `distill ingest logs.jsonl --format openai` → normalized, counts printed.
- **F2 Curate:** `distill curate --scrub-pii --min-score 0.6 --decontaminate evals.jsonl` → funnel
  printed (kept/dropped by reason).
- **F3 Export/train (OpenAI):** `distill train --provider openai --model gpt-4o-mini` → uploads,
  creates FT job, polls to completion, records model id.
- **F3b Train (local):** `distill train --provider unsloth --base llama-3.1-8b` → generates a pinned
  training config + launches (or prints the command if no GPU).
- **F4 Evaluate:** `distill eval --against gpt-4o` → runs val set on both → win-rate + cost table.
- **F5 Report:** `distill report --html report.html` → the shareable artifact.
- **Edge:** tiny dataset (<100 after curation) → warn "insufficient for FT" with threshold; mixed
  models in logs → filter by model; multi-turn conversations preserved; no GPU for unsloth → config +
  instructions emitted instead of crash.
- **Error/recovery:** FT job fails → status surfaced, resumable poll; judge/model key missing → skip
  LLM-scoring with warning (heuristics still run); interrupted curation → idempotent re-run.
- **Config change:** edit `distill.config.yaml` (PII rules, thresholds, prices).
- **Upgrade:** `pipx upgrade`; dataset store schema versioned + migrated.
- **Uninstall/export:** datasets are files + SQLite; `distill export --out dir/`; delete `./distill.db`.

---

## Section 4 — Golden-path terminal transcripts

**T1 Ingest + curate**
```
$ distill ingest logs.jsonl --format openai
ingested 48,211 conversations (gpt-4o: 41,003, gpt-4o-mini: 7,208)
$ distill curate --scrub-pii --min-score 0.6 --decontaminate evals.jsonl
curation funnel:
  48,211 → dedup exact −3,102 → near-dup −1,944 → pii-scrubbed (4,310 redactions)
  → quality<0.6 −9,871 → decontaminated −312 → kept 32,982
train/val split: 31,333 / 1,649
```
**T2 Train (OpenAI)**
```
$ distill train --provider openai --model gpt-4o-mini
uploaded file-abc123 (31,333 examples)
ft job ftjob-x9 created… status: running → succeeded (34m)
fine-tuned model: ft:gpt-4o-mini:acme:distill:1a2b
```
**T3 Eval + report (failure/success table)**
```
$ distill eval --against gpt-4o
val 1,649: ft-model win 61.2% / tie 22.4% / loss 16.4%  (judge: gpt-4o-mini rubric)
cost: $12.40/1k requests (gpt-4o) → $0.91/1k (ft:gpt-4o-mini)  — 93% cheaper
$ distill report --html report.html
wrote report.html
```
**T4 Failure transcript**
```
$ distill train --provider openai
error: no curated dataset found — run `distill curate` first
$ echo $?
2
```

---

## Section 5 — Complete API surface

### 5a REST — N/A v1 (pipeline CLI).

### 5b CLI (`distill`, Typer)
```
distill init | status
distill ingest <src> --format openai|litellm|langfuse [--model FILTER] [--since ISO]
distill curate [--scrub-pii] [--min-score F] [--decontaminate FILE] [--max-len N] [--dry-run]
distill export --format openai|hf --out PATH
distill train --provider openai|unsloth [--model M | --base B] [--suffix S]
distill eval [--against MODEL] [--judge MODEL] [--n N]
distill report [--html FILE] [--json FILE]
```
Exit: 0 ok, 1 eval regression (`--fail-on-loss`), 2 usage/missing-stage, 5 provider error.

### 5c MCP tools
`ingest({src,format})`, `curate({options})`, `train({provider,model})`, `evaluate({against})`,
`get_report() -> report`. (Lets an agent run the whole loop.)

### 5d Webhooks — N/A. Long jobs poll; `--notify-cmd` runs a user command on completion.

### 5e SDK (Python)
```python
from distill_llm import Pipeline
p = Pipeline("distill.config.yaml")
p.ingest("logs.jsonl", fmt="openai"); p.curate(scrub_pii=True); job = p.train(provider="openai")
```

### 5f Error taxonomy
| code | exit | meaning |
|---|---|---|
| `ok` | 0 | success |
| `regression` | 1 | ft model lost vs base with --fail-on-loss |
| `usage_error` | 2 | missing stage / bad args |
| `insufficient_data` | 2 | curated set below min threshold |
| `provider_error` | 5 | FT API / training failure |

---

## Section 6 — Architecture & pinned stack

Python 3.12 / Typer / Pydantic v2 / SQLite (dataset store) / `datasketch` (MinHash near-dup) /
`presidio-analyzer`-style regex+NER PII scrub (spaCy small model, offline) / LLM-judge via
OpenAI-compatible httpx / OpenAI FT API client / unsloth config generation / Jinja2 (HTML report) /
pytest / uv / ruff.
```mermaid
flowchart LR
  Logs[JSONL/LiteLLM/Langfuse] --> Norm[normalize]
  Norm --> Store[(SQLite dataset store)]
  Store --> Curate[dedup+pii+score+decontam]
  Curate --> Split[train/val]
  Split --> Train[OpenAI FT | unsloth LoRA]
  Split --> Eval[base vs ft + judge]
  Train --> Eval
  Eval --> Report[HTML/JSON + cost table]
```
Every stage is idempotent and recorded, so re-runs resume. Prices for the cost table are a pinned
`prices.yaml` (editable).

---

## Section 7 — Data model

```sql
CREATE TABLE conversations (id TEXT PRIMARY KEY, source TEXT, model TEXT, created_at TEXT,
  messages_json TEXT, n_turns INTEGER, tokens INTEGER, hash TEXT UNIQUE);
CREATE TABLE curation (conv_id TEXT PRIMARY KEY REFERENCES conversations(id), status TEXT,
  -- kept|dup_exact|dup_near|low_quality|decontaminated|too_long
  score REAL, pii_redactions INTEGER, split TEXT); -- train|val|null
CREATE TABLE jobs (id TEXT PRIMARY KEY, provider TEXT, base_model TEXT, ft_model TEXT,
  status TEXT, file_id TEXT, created_at TEXT, finished_at TEXT, detail_json TEXT);
CREATE TABLE evals (id TEXT PRIMARY KEY, job_id TEXT, against TEXT, win REAL, tie REAL, loss REAL,
  cost_before REAL, cost_after REAL, created_at TEXT);
```
Exports written to `./exports/`; scrubbed text replaces originals only in exports (store keeps both
the original hash and the redacted form; originals can be purged with `distill purge-raw`).

---

## Section 8 — Config & policy schemas

`distill.config.yaml`:
```yaml
database: ./distill.db
pii:
  enabled: true
  kinds: [email, phone, api_key, credit_card, person_name]
  mode: redact                    # redact | drop_conversation
quality:
  heuristics: true                # length, refusal, error patterns
  judge: { enabled: true, model: gpt-4o-mini, key_env: OPENAI_API_KEY }
min_dataset_size: 500
split: { val_ratio: 0.05, seed: 42 }
prices_file: ./prices.yaml
providers:
  openai: { key_env: OPENAI_API_KEY }
  unsloth: { base: llama-3.1-8b, output_dir: ./models }
```
**Invalid:** `split: { val_ratio: 1.2 }` → `config invalid: split.val_ratio must be in (0,0.5]`.

---

## Section 9 — Security & threat model

- Logs are sensitive by definition. All processing local; data leaves only to the chosen FT provider
  (explicit in output: "uploading N examples to OpenAI — Ctrl-C to abort").
- **Threats:** (1) *PII entering a fine-tune* → scrub stage on by default; `--dry-run` shows redactions;
  `drop_conversation` mode for strict shops. (2) *eval contamination inflating results* →
  decontamination stage vs provided eval set (MinHash similarity). (3) *key leakage in logs* → api_key
  PII pattern scrubs; keys never logged.
- Never logged: raw conversation content at info level, provider keys.

---

## Section 10 — Test plan & hard gates

- **Unit:** normalizers (3 formats); exact + near-dup; each PII pattern; heuristic scorer;
  decontamination; split determinism (seed); price math.
- **Integration:** full pipeline on a fixture log corpus with mock FT provider + mock judge → assert
  funnel numbers, export format validity (OpenAI FT JSONL validator), job state machine, eval math.
- **E2E:** reproduce T1-T4 with fixtures + mocks.
- **Litmus:** `examples/litmus/` — 25 log fixtures (dups, near-dups, PII-laden, low-quality, contamination
  pairs, multi-turn) with expected curation status each.
- **Gate:** `uv sync`, `ruff check/format --check`, `pytest`, e2e. Coverage 85% on
  `distill_llm/curate` (the correctness-critical core).

---

## Section 11 — Observability & ops

structlog JSON; every stage prints a deterministic funnel summary (the T1 block is the contract).
`distill status` = ops surface (counts per stage, running jobs). Long-running FT polls are resumable.
No server.

---

## Section 12 — Packaging & release

PyPI `distill-llm` (CLI `distill`); Docker image (CPU; GPU dockerfile variant for unsloth); release
workflow on tag → PyPI + GH Release + changelog.

---

## Section 13 — Repo layout & governance

```
distill/
  distill_llm/{__init__,cli,config,ingest/{openai,litellm,langfuse},store,curate/{dedup,pii,score,
    decontam,split},train/{openai_ft,unsloth_gen},eval,report,prices,mcp_server}.py
  templates/report.html.j2  prices.yaml
  tests/{unit,integration,e2e}/ examples/{litmus,quickstart}/ docs/ launch-assets/product-hunt/
  Dockerfile Dockerfile.gpu pyproject.toml
  README.md LICENSE CHANGELOG.md CONTRIBUTING.md CODE_OF_CONDUCT.md SECURITY.md DECISIONS.md
  .env.example .gitignore .github/{workflows/{ci,release}.yml,ISSUE_TEMPLATE/*}
```
ruff, MIT.

---

## Section 14 — README & docs

README hero "Your logs already know the answers."; quickstart = T1-T3; the cost table as the hero
image; comparison table (Distill vs OpenPipe vs Langfuse-export-DIY vs Shadow — columns: self-hosted,
logs→dataset curation, PII scrub, decontamination, FT drive, before/after eval + cost report).
docs/index.html: Problem (paying frontier prices for solved distributions), pipeline funnel, sample
report, local-LoRA path, comparison, FAQ.

---

## Section 15 — Product Hunt launch kit

- **Tagline:** "Your logs already know the answers. Turn them into a cheaper model."
- **Gallery:** (1) hero + "93% cheaper" cost table; (2) curation funnel terminal; (3) win/tie/loss eval
  bar; (4) PII redaction dry-run; (5) comparison table.
- **generate_assets.mjs:** Playwright deterministic render.
- **Demo (45s):** ingest logs → curate (funnel) → train → eval shows win-rate + the bill dropping.
- **Seed issues:** DPO stage; more ingest formats (Helicone, Braintrust); LiteLLM router config
  emitter; multi-GPU recipe; scheduled re-distill.

---

## Section 16 — Single build checklist (one phase)

1. Scaffold tree + pyproject + ruff + CI skeleton.
2. Config + prices loader + `init`/`status` + SQLite store + migrations.
3. Ingest normalizers (openai/litellm/langfuse) + token counting.
4. Curation: exact dedup → MinHash near-dup → PII scrub (regex+NER, offline) → heuristic scorer →
   optional judge → decontamination → seeded split. Idempotent, funnel-printing.
5. Exporters (OpenAI FT JSONL + HF) + format validators.
6. Train drivers: OpenAI FT (upload/create/poll/resume) + unsloth config-gen/launch.
7. Eval: base-vs-ft on val, judge rubric, win/tie/loss + cost math from prices.yaml.
8. Report HTML/JSON.
9. CLI + exit codes + `--dry-run`/`--fail-on-loss`; `purge-raw`.
10. MCP tools + Python SDK.
11. Litmus (25) + tests unit/integration/e2e reproducing T1-T4 (mock providers).
12. Docker (CPU/GPU) + PyPI + release workflow.
13. README + docs + launch assets + generator + governance + DECISIONS.md.

**Verification gate:**
```
uv sync
ruff check . && ruff format --check .
pytest
python scripts/verify_transcripts.py   # T1-T4 with fixtures + mocks
docker build -t distill-llm .
```

---

## Section 17 — Decisions ledger

| Decision | Value |
|---|---|
| Package/CLI | PyPI `distill-llm`, command `distill` |
| Store | SQLite `./distill.db` |
| Ingest formats v1 | openai JSONL, litellm DB, langfuse export |
| Dedup | exact hash + MinHash (threshold 0.9) |
| PII | on by default, redact mode, offline NER (spaCy small) |
| Judge | optional, skipped without key |
| Min dataset | 500 curated examples (warn below) |
| Split | 5% val, seed 42 |
| Providers | openai FT + unsloth LoRA (config-gen when no GPU) |
| Prices | pinned prices.yaml, user-editable |
| Data egress | only to chosen FT provider, announced before upload |
| Telemetry | none |
| License | MIT |
| Python min | 3.12 |
