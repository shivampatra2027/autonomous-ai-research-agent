# Autonomous AI Research Agent Integrated With Rag

An AI-powered research automation system built entirely with **n8n**, designed to collect information from multiple sources (with pagination), generate structured AI-powered insights, route through **human-in-the-loop approval**, and index verified reports into a **persistent Qdrant RAG knowledge base**—all self-hosted in **Docker**.

> Turning research queries into verified, permanently searchable intelligence through workflow automation and AI agents.

## Overview

The Autonomous AI Research Agent is an end-to-end AI automation project demonstrating how **n8n** workflow orchestration, external REST APIs, Large Language Models (LLMs), human approval gates, and persistent Retrieval-Augmented Generation (RAG) work together—without any external orchestration framework.

The system accepts queries either manually or via an **authenticated `POST` Webhook API**, fetches **Wikipedia** and **paginated Hacker News** data in parallel, synthesizes structured JSON using **Groq**, deepens the analysis via a tool-calling **AI Agent**, returns the JSON response immediately (including the signed **`approval_url`**), pauses for **human approval**, and embeds **only approved reports** into a persistent **Qdrant Vector Database** for interactive **RAG chat**.

## Architecture

```mermaid
flowchart TD
    A([Manual Trigger]) --> B[Edit Fields]
    W([Webhook POST + Header Auth]) --> C[Code in JavaScript]
    B --> C

    C --> D[HTTP Request: Wikipedia API]
    C --> H[HN Req: Hacker News API - 3 Pages]

    D -->|Error| ERR[API Error Handler]
    D --> E{IF: Results > 0?}
    E -->|False| G[Edit Fields 2: No Results Fallback]
    E -->|True| F[Split Out]
    F --> I[Edit Fields 1: Clean JSON & Strip HTML]
    I --> J[Aggregate]

    H --> O[HN Search: Merge Pages, Dedupe & Top 6]

    J --> P[Merge: Combine by Position]
    O --> P

    P --> K[Basic LLM Chain]
    K --- QM1[Groq Chat Model]
    K --- L[Structured Output Parser]
    L -.->|Auto-fix| QM1

    K --> M{Switch: Difficulty}
    M -->|0: Beginner| BEG[Fast Beginner Path]
    M -->|1: Intermediate| N[AI Agent: Technical Editor]
    M -->|2: Advanced| N

    N --- QM2[Groq Chat Model]
    N --- R[Simple Memory]
    N --- S[wikipedia_search Tool + $fromAI]

    N --> RW[Respond to Webhook: JSON + approval_url]
    RW --> WT[Wait: Signed Approval Form]
    WT --> AP{If1: Approved?}

    AP -->|False| REJ[Rejected Node]
    AP -->|True| PREP[Prepare RAG Document]
    PREP --> VS[(Qdrant Vector Store: Insert)]
    VS --- EMB1[Embeddings Google Gemini]
    VS --- DL[Default Data Loader]
    DL --- TS[Recursive Character Text Splitter]

    CT([When chat message received]) --> RAG[Rag Chat Again: AI Agent]
    RAG --- QM3[Groq Chat Model]
    RAG --- MEM2[Simple Memory]
    RAG --- KB[(research_kb: Qdrant Retrieve Tool)]
    KB --- EMB2[Embeddings Google Gemini]
```

### Workflow Layers

- **Input & API Layer:** Dual trigger via `Manual Trigger` (`Edit Fields`) and authenticated `Webhook` (`POST /research-engine`, `Header Auth: x-api-key`), normalized by `Code in JavaScript` (`raw.body ?? raw`).
- **Parallel Data Collection + Pagination:** Simultaneous `GET` calls to the **Wikipedia MediaWiki API** (with `User-Agent` header) and **Hacker News Algolia Search API** (**3 paginated pages** via `$pageCount`, `500 ms` interval, capped at `Max Pages: 3`).
- **Reliability & Transformation Layer:** `Retry On Fail`, `On Error: Continue (using error output)`, `IF` empty-result guard, `Split Out`, HTML-stripping `Edit Fields`, `Aggregate`, deduplication/ranking across paginated HN results (`$input.all().flatMap()`), and `Merge` (`Combine by Position`).
- **AI Synthesis Layer:** `Basic LLM Chain` with **Groq**, `System` prompt rules, and `Structured Output Parser` (with auto-fix wired to Groq).
- **Routing & Agentic Layer:** `Switch` routes by `difficulty` (`Beginner`, `Intermediate`, `Advanced`) to a tool-calling **`AI Agent`** equipped with `Simple Memory` (composite session key) and a custom **`wikipedia_search`** `HTTP Request` Tool (`$fromAI`).
- **Response & Human-in-the-Loop Layer:** `Respond to Webhook` returns the JSON report immediately along with **`$execution.resumeFormUrl`** (`approval_url`) before `Wait` (`Resume: On Form Submitted`) pauses with 0% CPU for human review (`Approve` / `Reject` + `Reviewer Notes`).
- **Persistent RAG Ingestion (`If1 → true`):** `Prepare RAG Document` → `Default Data Loader` → `Recursive Character Text Splitter` (`500` chars, `50` overlap) → **Google Gemini Embeddings** → **Qdrant Vector Store** (`approved_research_kb`, persisted in Docker volume `qdrant_data`).
- **Persistent RAG Chat (Standalone):** `Chat Trigger` → `Rag Chat Again` (`AI Agent`) → `research_kb` (**Qdrant Vector Store** in `Retrieve Documents as Tool` mode, `Limit: 4`, matching **Google Gemini Embeddings**).

## Tech Stack

| Technology | Purpose |
|---|---|
| **n8n (Docker)** | End-to-end workflow orchestration (`n8n_data` volume persistence) |
| **Qdrant (Docker)** | Persistent vector database (`qdrant_data` volume on `n8n-net`) |
| **JavaScript (`Code` node)** | Dual-trigger normalization, HTML cleanup, pagination merge & deduplication |
| **Groq (`llama-3.3-70b-versatile`)** | Fast LLM inference, structured JSON generation, and tool calling |
| **AI Agent (`Basic LLM Chain` + `AI Agent`)** | Multi-stage synthesis and autonomous ReAct tool-calling loop |
| **Structured Output Parser** | Schema-enforced JSON responses with auto-fix |
| **Google Gemini Embeddings** | Semantic vector embeddings for RAG ingestion & retrieval |
| **Recursive Character Text Splitter** | Document chunking (`500` size, `50` overlap) |
| **Wikipedia & Hacker News APIs** | Parallel encyclopedic + paginated tech-discussion sources |
| **Webhook & Respond to Webhook** | Authenticated `POST` REST API endpoint (`Header Auth` + `approval_url`) |
| **Wait (Form Submitted)** | Human-in-the-loop approval with signed `?signature=` links |
| **Simple Memory** | Session-scoped conversational context |

## Current Features

- [x] Dual-trigger execution (`Manual Trigger` + `POST` Webhook)
- [x] Webhook authentication (`Header Auth` with `x-api-key`)
- [x] Live JSON API response (`Respond to Webhook` returning `approval_url` via `$execution.resumeFormUrl`)
- [x] Parallel multi-source collection (**Wikipedia + paginated Hacker News**)
- [x] Native API Pagination (`$pageCount`, stop condition, `Max Pages: 3`, `500 ms` delay)
- [x] JavaScript data transformation, HTML stripping, deduplication & popularity ranking
- [x] Conditional branching (`IF` and `Switch` by difficulty)
- [x] Data splitting, aggregation, `Loop Over Items` batching concepts, and parallel `Merge` (`Combine by Position`)
- [x] Workflow error handling (`Retry On Fail`, error output branch, empty-result fallback)
- [x] Groq LLM integration with `System` prompt separation
- [x] `Structured Output Parser` with auto-fix
- [x] Autonomous `AI Agent` with custom `$fromAI` tool (`wikipedia_search`)
- [x] Rate-limit guardrails (`Max Iterations: 3`, prompt tool budget, payload limits)
- [x] `Simple Memory` with composite session keys (`requested_by_topic`)
- [x] Human-in-the-loop approval (`Wait` signed form + `Approve` / `Reject` branching)
- [x] Persistent **Qdrant** vector database in Docker (`approved_research_kb`)
- [x] Automated RAG ingestion of **approved-only** reports (`500` / `50` chunking + Gemini Embeddings)
- [x] Interactive RAG chat assistant (`Chat Trigger` + `research_kb` Qdrant retrieval tool)

## Key Implementation Snippets

### Dual-Trigger Input Normalization (`Code in JavaScript`)
```javascript
const raw = $input.first().json;
const src = raw.body ?? raw; // Webhook wraps payload in .body; Edit Fields doesn't

const topic = src.topic || src.research_topic;
const difficulty = src.difficulty || 'Intermediate';
const requested_by = src.requested_by || 'Unknown';

return [{
  json: {
    topic,
    difficulty,
    requested_by,
    status: 'Research initiated',
    message: `Starting ${difficulty} research on ${topic}`
  }
}];
```

### Multi-Page Hacker News Merge, Deduplication & Top 6 (`HN Search`)
```javascript
const allHits = $input.all().flatMap(item => item.json.hits || []);

const unique = Array.from(new Map(allHits.map(h => [h.objectID, h])).values());
const topHits = unique
  .sort((a, b) => (b.points ?? 0) - (a.points ?? 0))
  .slice(0, 6);

const hn_articles = topHits.map(h => ({
  title: h.title,
  url: h.url || `https://news.ycombinator.com/item?id=${h.objectID}`,
  points: h.points ?? 0,
  comments: h.num_comments ?? 0,
}));

return [{ json: { hn_articles, total_fetched: allHits.length } }];
```

### `Respond to Webhook` JSON Body (Returns Report + Approval URL)
```javascript
{{ { "status": "pending_approval", "approval_url": $execution.resumeFormUrl, "topic": $('Code in JavaScript').first().json.topic, "difficulty": $('Code in JavaScript').first().json.difficulty, "requested_by": $('Code in JavaScript').first().json.requested_by, "report": $json.output } }}
```

### HTML Snippet Cleanup (`Edit Fields 1`)
```javascript
{{ $json.snippet.replace(/<[^>]*>/g, '') }}
```

### Testing the Live Production Webhook (`cmd`)
```cmd
curl -X POST "http://localhost:5678/webhook/research-engine" -H "x-api-key: YOUR_SECRET_KEY" -H "Content-Type: application/json" -d "{\"topic\":\"Agentic AI\",\"difficulty\":\"Intermediate\",\"requested_by\":\"Shivam\"}"
```

## Docker Setup (n8n + Persistent Qdrant)

```cmd
# One-time setup: shared network + persistent Qdrant container
docker network create n8n-net
docker network connect n8n-net n8n
docker run -d --name qdrant --network n8n-net -p 6333:6333 -v qdrant_data:/qdrant/storage qdrant/qdrant

# Daily startup thereafter
docker start qdrant n8n
```

- **n8n Editor:** `http://localhost:5678`
- **Qdrant Dashboard:** `http://localhost:6333/dashboard`
- **Qdrant URL inside n8n credentials:** `http://qdrant:6333` *(API Key left blank for local Docker)*

## Debugging Lessons Learned

| Issue | Root Cause | Fix |
|---|---|---|
| Wikipedia returned HTML (`MediaWiki API result`) | Missing `format=json` (defaults to `jsonfm`) | Add `format=json` query parameter |
| `Unrecognized parameters: list_` | Trailing space in parameter name `"list "` | Retype `list` without trailing spaces |
| HN Search returned `hits: []` (`query=%7B%7B...`) | `query` left in **Fixed** mode | Switch `query` to **Expression** |
| Pagination expression preview showed `undefined` | `$response` / `$pageCount` only exist at runtime | Execute the step; set `Max Pages: 3` |
| `Aggregate` returned empty `[]` | Mode left on `Individual Fields` | Set to `All Item Data (Into a Single List)` |
| Built-in Wikipedia tool failed (`Network response was not ok`) | Missing `User-Agent` header | Replace with custom `HTTP Request` Tool + `User-Agent` |
| `attempted to call tool 'HTTP.Request1'` | Space in tool node name + model validation | Rename tool to `wikipedia_search` + use `llama-3.3-70b-versatile` |
| Groq `429` (`OTPM: Limit 1000`) / runaway loop | Back-to-back calls & tight free-tier cap | `Max Iterations: 3`, `Retry On Fail` (`5000 ms`), use `llama-3.3-70b-versatile` |
| `Edit Fields is unexecuted` on Webhook run | Webhook bypasses `Edit Fields` | Reference `$('Code in JavaScript').first().json.requested_by` |
| Production webhook returned `404` | Workflow not yet published | Click **Publish** (top right) for `/webhook/...` URL |
| Approval form didn't auto-open in Production | Production runs execute in the background | Return `$execution.resumeFormUrl` in `Respond to Webhook` |
| Qdrant credential failed with `http://localhost:6333` | Inside Docker, `localhost` is the `n8n` container | Use `http://qdrant:6333` on shared `n8n-net` network |
| Qdrant node had no `Embedding` / `Document` ports | Selected REST `Qdrant` (`Create Collection`) node | Use AI **`Qdrant Vector Store`** node instead |
| `approved_research_kb` missing in `From list` dropdown | Collection didn't exist yet | Switch selector to **`By ID`** and type `approved_research_kb` |
| `Simple Memory` error in RAG Chat | Copied `Define below` expression | Change Session ID to `Connected Chat Trigger Node` |
| Part A triggered `Chat Trigger` | Green wire connected into trigger | Remove wire; share data via `approved_research_kb` collection |

## Golden Rule of RAG

> **Your Qdrant Collection (`approved_research_kb`) and `Embedding Model` (`Embeddings Google Gemini`) in Retrieval (`research_kb`) MUST match Ingestion identically.** Otherwise query vectors and stored document vectors live in incompatible spaces.

## Repository Structure

```text
autonomous-ai-research-agent/
│
├── workflows/
│   └── research-agent.json
│
├── screenshots/
│   └── workflow-architecture.png
│
├── documentation/
│   ├── architecture.md
│   └── setup-guide.md
│
├── examples/
│   └── sample-output.json
│
├── README.md
└── .gitignore
```

## Getting Started

### Prerequisites

- **Docker Desktop** (for self-hosted `n8n` + `Qdrant`)
- **Groq API key** (for LLM chains & AI Agents)
- **Google Gemini API key** (for RAG embeddings — Groq does not provide an embeddings endpoint)

### Installation

1. Clone the repository:

```bash
git clone https://github.com/shivampatra2027/autonomous-ai-research-agent.git
```

2. Start **n8n** and **Qdrant** on the shared Docker network (`n8n-net`).
3. Open n8n (`http://localhost:5678`) and import the workflow JSON from `workflows/`.
4. Configure credentials securely inside n8n: **Groq**, **Google Gemini**, **Qdrant** (`http://qdrant:6333`), and **Webhook Header Auth** (`x-api-key`).
5. Click **Publish**, send a `POST` request to `/webhook/research-engine`, open the returned **`approval_url`** to approve and store the report in **Qdrant**, then query it anytime via **`Open Chat`**!

> **Important:** API credentials are never committed to this repository.

## Future Improvements

- [ ] Wire `No Results Fallback` and `API Error Handler` into `Respond to Webhook` with proper HTTP status codes
- [ ] Add automated Slack/Email/Telegram delivery for the approval link
- [ ] Add modular sub-workflows (`Execute Workflow`) and a centralized `Error Trigger` workflow
- [ ] Add automated AI evaluations (RAG faithfulness & relevance checks)
- [ ] Deploy to a cloud VPS with Docker Compose + HTTPS for 24/7 public access
- [ ] Add latency & LLM token cost tracking

## Learning Objectives Completed

- [x] **Level 1:** Workflow orchestration, expressions, JSON, `If`, `Switch`, `Split Out`, `Aggregate`, `Merge`, `Loop Over Items`
- [x] **Level 2:** REST APIs, API pagination, Webhooks, authentication, retries, error handling, Docker networking
- [x] **Level 3:** `AI Agent`, system prompts, `Structured Output Parser`, tool calling (`$fromAI`), memory, human approval (`$execution.resumeFormUrl`)
- [x] **Level 4:** Document chunking, embeddings, persistent **Qdrant** vector database, interactive RAG chat

## Project Status

**Status:** v1.0 Complete — Persistent End-to-End AI Research & RAG System

## Author

**Shivam Patra**

- GitHub: [@shivampatra2027](https://github.com/shivampatra2027)
- LinkedIn: [shivampatra49](https://www.linkedin.com/in/shivampatra49/)

---

*Built with curiosity, automation, and the belief that What if it works?*

<img width="1741" height="343" alt="image" src="https://github.com/user-attachments/assets/72bcc5ab-f907-4033-b1b6-23f16a56ffd0" />


If you find this project interesting, consider giving the repository a star!
