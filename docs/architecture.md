# Architecture & Engineering Design Notes

## 1. System Overview

```mermaid
flowchart TD
    M["Manual Trigger\n(Edit Fields)"] --> N["Normalize & Validate\n(Code in JavaScript)"]
    W["POST /webhook/research-engine\n(Header Auth: x-api-key)"] --> N
    N --> V{"Validate Input"}
    V -- "false" --> E400["Respond 400\nvalidation_error"]
    V -- "true" --> WIKI["Wikipedia MediaWiki API\n(timeout 10s, 3 retries)"]
    V -- "true" --> HN["HN Algolia API\n(3 pages, 500ms interval, 3 retries)"]

    WIKI --> WI{"Wiki results > 0?"}
    WI -- "true" --> SO["Split Out -> Clean HTML & Entities -> Aggregate"]
    WI -- "false" --> EF["Empty Wiki Fallback\n(data: [])"]
    SO --> MG["Merge\n(Combine by Position)"]
    EF --> MG
    HN --> HNS["HN Search\n(dedupe, rank, top 6)"] --> MG

    MG --> CS{"Any sources > 0?"}
    CS -- "false" --> E404["Respond 404\nno_sources_found"]
    CS -- "true" --> LLM["Basic LLM Chain\n(Groq + Structured Output Parser)"]

    LLM --> SW{"Switch\n(Beginner / Intermediate / Advanced)"}
    SW --> AG["AI Agent\n(Groq + Gemini Fallback + wikipedia_search)"]
    AG --> R202["Respond 202 Accepted\n(report + approval_url + doc_id)"]
    R202 --> WAIT["Wait: Human Approval Form\n(Decision + Reviewer Notes)"]
    WAIT --> DEC{"Approved?"}
    DEC -- "false" --> REJ["Rejected Node\n(audit payload)"]
    DEC -- "true" --> PREP["Prepare RAG Document\n(text + metadata)"]
    PREP --> LOADER["Default Data Loader\n(Recursive Splitter 500/50)"]
    LOADER --> QIN["Qdrant Vector Store\n(approved_research_kb)"]

    CHAT["Chat Trigger"] --> RAG["Rag Chat Again\n(Grounded AI Agent)"]
    RAG <--> QRET["research_kb\n(Qdrant retrieve-as-tool, topK=4)"]
```

## 2. API Contract (`POST /webhook/research-engine`)

### Request Headers
- `Content-Type: application/json`
- `x-api-key: <secret>` (n8n Header Auth)

### Request Body
| Field | Type | Required | Rules |
| :--- | :--- | :---: | :--- |
| `topic` (or `research_topic`) | string | Yes | Trimmed, 2–200 chars |
| `difficulty` | string | No | `Beginner`, `Intermediate` (default), or `Advanced` (case-insensitive) |
| `requested_by` | string | No | Defaults to `"Unknown"`, truncated to 80 chars |

### Response Codes
| Status | Condition | Body `status` |
| :---: | :--- | :--- |
| `202 Accepted` | Valid request synthesized; paused awaiting human approval | `pending_approval` (includes `request_id`, `doc_id`, `approval_url`, `report`) |
| `400 Bad Request` | Missing/short/long `topic` or invalid `difficulty` | `validation_error` (includes `errors[]`) |
| `401` / `403` | Missing or invalid `x-api-key` header | n8n Header Auth rejection |
| `404 Not Found` | Both Wikipedia and Hacker News returned zero usable items | `no_sources_found` |

## 3. RAG Data & Retrieval Contract

**Golden Rule:** Ingestion (`Qdrant Vector Store`) and retrieval (`research_kb`) MUST share:
- Collection ID: `approved_research_kb`
- Embedding provider & exact model version (configured inside both Google Gemini Embedding nodes)

Each indexed chunk carries metadata set in `Default Data Loader`:
`doc_id`, `request_id`, `topic`, `difficulty`, `requested_by`, `approved_at`, `reviewer_notes`, `source_urls`, `embedding_provider`.

### Known Limitation (Next Phase: Phase 2)
Right now, approving the same `doc_id` twice still appends duplicate chunks in Qdrant. Phase 2 will add a delete-by-`doc_id` HTTP step (or deterministic Qdrant point IDs via UUIDv5) before inserting updated reports, plus a minimum similarity score threshold and persistent audit table for approvals/rejections.

## 4. Security & Reliability Threat Model

| Risk | Mitigation in v2.0 | Remaining Gap (Phase 2/4) |
| :--- | :--- | :--- |
| **Indirect prompt injection** via Wikipedia/HN text | Untrusted sources wrapped in `<untrusted_sources>` delimiters; system prompts explicitly prohibit following embedded directives | Add automated injection test runs in eval harness |
| **Unauthenticated vector DB exposure** | `docker-compose.yml` binds Qdrant to `127.0.0.1:6333:6333` only | Enable `QDRANT_API_KEY` + TLS in any non-local deployment |
| **Stale human-approval executions** | `EXECUTIONS_DATA_PRUNE=true` and `EXECUTIONS_DATA_MAX_AGE=168` in Compose | Configure Wait-node timeout & notification delivery |
| **Upstream API failures / rate limits** | 10s timeouts, 3 retries, `continueRegularOutput` on Wiki/HN, 500ms HN pagination interval, `Check Sources` 404 guard | Add centralized `Error Trigger` alerting workflow |
| **LLM 429 / malformed JSON** | Structured Output Parser auto-fix + `maxIterations: 3` + Gemini fallback on AI Agent | Track token usage, latency, and cost per execution |
| **Secret leaks in Git** | Sanitized credential IDs in workflow JSON, `.gitignore`, `scripts/validate_workflow.py` + `gitleaks` CI | Rotate `x-api-key` if ever shared externally |

## 5. Design Tradeoffs: Why n8n (and When NOT to Use It)

Senior AI engineering is knowing the limits of your orchestration tool:

| Dimension | n8n (this project) | Code-first (Python + LangGraph / Temporal) |
| :--- | :--- | :--- |
| **Time to prototype** | Very fast visual wiring of APIs, webhooks, and HITL forms | Higher initial boilerplate |
| **Human-in-the-loop pause** | Built-in `Wait` node with signed form URLs | Requires durable state checkpointing (DB + queue) |
| **Git diffs & code review** | Large JSON diffs; requires static validator scripts | Clean line-by-line PR diffs |
| **Unit testing & AI evals** | Harder to mock individual nodes cleanly | Native `pytest`, CI eval gates, deterministic replays |
| **RAG control (hybrid/rerank)** | Limited to exposed node parameters | Full control over BM25+dense hybrid search, reranking, UUIDv5 upserts |

**Takeaway:** n8n shines for fast internal automation, webhook glue, and human-in-the-loop prototypes. For multi-tenant SaaS products, complex hybrid RAG pipelines, or strict CI-gated LLM evals, migrate the core research/RAG engine to a typed Python service (e.g., FastAPI + LangGraph + Qdrant SDK) while keeping n8n for lightweight triggers and notifications.
