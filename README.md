# Autonomous AI Research Agent (Persistent Qdrant RAG)

An end-to-end **agentic AI research automation system** built with **n8n**, **Groq**, **Google Gemini**, and **Qdrant**—featuring authenticated webhooks, input validation, parallel paginated API collection, structured JSON synthesis, difficulty-aware tool calling, human-in-the-loop approval, and persistent Retrieval-Augmented Generation (RAG).

> **v2.0 Engineering Upgrade:** This repository was audited and hardened from a v1.0 learning prototype into a reproducible, validated, security-conscious reference architecture. See [What Changed in v2.0](#what-changed-in-v20-audit--fixes) below.

---

## Architecture

```text
Manual / POST Webhook (x-api-key)
        │
        ▼
Normalize & Validate Input ──(invalid)──▶ HTTP 400 validation_error
        │
        ├──▶ Wikipedia API (10s timeout, 3 retries) ──▶ Clean HTML + Entities ──┐
        └──▶ HN Algolia API (3 pages, 500ms delay)  ──▶ Dedupe + Top 6 ────────┤
                                                                               ▼
                                                                      Merge + Check Sources
                                                                               │
                                                                 (empty) ──▶ HTTP 404
                                                                               │
                                                                               ▼
                                                          Basic LLM Chain (Structured JSON)
                                                                               │
                                                                               ▼
                                                   Switch (Beginner / Intermediate / Advanced)
                                                                               │
                                                                               ▼
                                              AI Agent (Groq + Gemini Fallback + wikipedia_search)
                                                                               │
                                                                               ▼
                                                    Respond 202 Accepted (+ approval_url, doc_id)
                                                                               │
                                                                               ▼
                                                Wait: Human Approval Form (Decision + Reviewer Notes)
                                                       ├── Reject ──▶ Rejected Audit Payload
                                                       └── Approve ─▶ Metadata + 500/50 Chunking
                                                                      ──▶ Gemini Embeddings
                                                                      ──▶ Qdrant (approved_research_kb)

Standalone Chat Trigger ──▶ Grounded RAG Agent ◀──▶ research_kb (Qdrant retrieve-as-tool, topK=4)
```

Full diagram, API contract, RAG schema, threat model, and design tradeoffs: **[`docs/architecture.md`](docs/architecture.md)**.

---

## What Changed in v2.0 (Audit & Fixes)

An automated and manual audit of the original v1.0 workflow uncovered several real production bugs—every one is now fixed and regression-tested by [`scripts/validate_workflow.py`](scripts/validate_workflow.py):

| Finding | Impact in v1.0 | Fix in v2.0 |
| :--- | :--- | :--- |
| **`research_kb` used `vectorStoreInMemory`** | RAG chat never queried Qdrant; lost all data on restart | Switched to `vectorStoreQdrant` pointing at `approved_research_kb` |
| **Empty Wikipedia loop** | `If (false) -> Edit Fields2 -> Edit Fields` caused an infinite loop | Replaced with `Empty Wiki Fallback` -> `Merge` + `Check Sources` (HTTP `404` if both empty) |
| **Unconnected `Switch` branches** | `Beginner` and `Advanced` webhook requests silently dropped | Connected all 3 difficulty branches to a difficulty-aware `AI Agent` |
| **Missing `approval_url` & status code** | Webhook returned `200 success` without `approval_url` | Returns `202 Accepted`, `pending_approval`, `request_id`, `doc_id`, and `approval_url` |
| **Duplicate Wikipedia block in prompt** | Wasted tokens & risked Groq 429 rate limits | Removed duplicate block; added `<untrusted_sources>` prompt-injection delimiters |
| **Missing `Reviewer Notes` form field** | `Rejected Node` always fell back to `"No reason provided"` | Added `Reviewer Notes` textarea and wired notes into both approval metadata and rejection audit |
| **Hardcoded `"Intermediate"` in Agent prompt** | Wrong tone/depth for Beginner & Advanced topics | Dynamically parameterized prompt by `difficulty` |
| **Missing validation & unescaped entities** | Bad requests hit external APIs; null snippets threw errors | Added `Validate Input` (HTTP `400`), null guards, and HTML entity decoding |
| **Unreliable defaults** | `HN Req` lacked retries/interval; typo in RAG prompt; 0-byte `docs.pdf` | Added timeouts/retries/500ms delay, renamed `wikipedia_search`, fixed RAG prompt with citations & abstention, removed empty PDF |

---

## Repository Structure

```text
autonomous-ai-research-agent/
├── .github/workflows/ci.yml      # Workflow validator, JSON/Python syntax & gitleaks secret scan
├── docs/
│   └── architecture.md           # Mermaid diagram, API/RAG contracts, threat model & tradeoffs
├── evals/
│   └── golden_queries.json       # Starter golden dataset (in-KB, abstention, prompt injection)
├── examples/
│   └── sample-output.json        # Illustrative HTTP 202 webhook response contract
├── scripts/
│   ├── validate_workflow.py      # Offline n8n JSON validator (graph, RAG parity, secrets)
│   └── smoke_test.py             # Live webhook tests (401/403, 400, 202 + schema checks)
├── workflows/
│   └── research-agent.json       # Hardened v2.0 n8n workflow (sanitized credential IDs)
├── docker-compose.yml            # Reproducible n8n + Qdrant stack (localhost-only ports)
├── .env.example                  # Required environment variables template
├── .gitignore
└── README.md
```

---

## Quickstart

### 1. Start n8n and Qdrant with Docker Compose
```bash
git clone https://github.com/shivampatra2027/autonomous-ai-research-agent.git
cd autonomous-ai-research-agent
cp .env.example .env
# Set N8N_IMAGE_TAG (match your local n8n version via `docker exec n8n n8n --version`)
# and N8N_ENCRYPTION_KEY (generate via `openssl rand -hex 32`).
docker compose up -d
```

- **n8n Editor:** `http://localhost:5678`
- **Qdrant Dashboard:** `http://localhost:6333/dashboard` (bound strictly to `127.0.0.1`)
- **Qdrant URL inside n8n credentials:** `http://qdrant:6333`

### 2. Import & Bind Credentials
1. Open n8n → **Import from File** → select `workflows/research-agent.json`.
2. Re-bind the four credentials inside n8n (never committed to Git):
   - **Groq API**
   - **Google Gemini API** (used for both ingestion & retrieval embeddings — pin the exact same model name in both nodes!)
   - **Qdrant API** (`http://qdrant:6333`)
   - **Webhook Header Auth** (`x-api-key`)
3. Publish/activate the workflow.

### 3. Validate & Smoke Test
```bash
# Offline structural, RAG parity, cycle, and secret checks (runs in CI)
python3 scripts/validate_workflow.py workflows/research-agent.json

# Live webhook integration tests (401/403, 400, and 202 with approval_url)
RESEARCH_WEBHOOK_URL="http://localhost:5678/webhook/research-engine" \
RESEARCH_API_KEY="your-secret-key" \
python3 scripts/smoke_test.py
```

---

## Manual Test (`curl`)

```bash
curl -X POST "http://localhost:5678/webhook/research-engine" \
  -H "x-api-key: YOUR_SECRET_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "topic": "Agentic AI",
    "difficulty": "Intermediate",
    "requested_by": "Shivam"
  }'
```

Open the returned `approval_url` to approve (indexes into Qdrant) or reject (records reviewer notes), then query approved intelligence via n8n's **Chat Trigger**.

---

## Roadmap (Turning v2.0 into a Benchmark-Backed AI System)

- [x] **Phase 1 — Correctness & Foundation:** Fix workflow bugs, Qdrant retrieval parity, validation (`400`/`404`/`202`), prompt-injection delimiters, Docker Compose, static validator, smoke tests, and CI.
- [ ] **Phase 2 — Idempotent RAG & Auditability:** Delete-by-`doc_id` (or UUIDv5 point IDs) before upsert, minimum similarity threshold, metadata filtering by `difficulty`/`topic`, and persistent approval/rejection audit log.
- [ ] **Phase 3 — Automated AI Evals & Observability:** Python evaluation runner executing `evals/golden_queries.json` (Hit@4, MRR, citation faithfulness via LLM-as-judge, abstention accuracy, injection resilience, latency & token cost per run).
- [ ] **Phase 4 — Modularization & Hybrid Architecture:** Split into sub-workflows + centralized `Error Trigger` alerting, and add a comparative Python/LangGraph implementation to benchmark code-first vs. n8n orchestration.

---

## Key Debugging Lessons Learned

| Issue | Root Cause | Fix |
| :--- | :--- | :--- |
| Wikipedia returned HTML | Missing `format=json` (defaults to `jsonfm`) | Add `format=json` query parameter |
| HN Search returned `hits: []` | `query` parameter left in Fixed mode | Switch `query` to Expression mode |
| Built-in Wikipedia tool failed | Missing `User-Agent` header | Replace with custom `wikipedia_search` HTTP Request Tool + `User-Agent` |
| Groq `429` / runaway tool loop | Back-to-back calls & tight OTPM limits | `maxIterations: 3`, retries, Gemini fallback model, top-6 HN cap |
| Qdrant unreachable from n8n | `localhost` inside n8n container points to n8n | Use `http://qdrant:6333` on shared `n8n-net` Docker network |
| Silent empty RAG answers | Retrieval node left on `vectorStoreInMemory` | Switch `research_kb` to `vectorStoreQdrant` matching `approved_research_kb` |
| Production approval URL didn't auto-open | Production webhook runs asynchronously | Return `$execution.resumeFormUrl` with HTTP `202 Accepted` |
| Infinite loop on 0 Wikipedia results | False branch wired back to `Edit Fields` | Route through `Empty Wiki Fallback` → `Merge` → `Check Sources` |

## License

MIT — or add your preferred license file before publishing widely.
