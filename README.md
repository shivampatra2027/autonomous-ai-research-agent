# Autonomous AI Research Agent

An AI-powered research automation system built entirely with **n8n**, designed to collect information from multiple sources, process research data, generate structured AI-powered insights, route through **human-in-the-loop approval**, and index verified reports into a **native RAG knowledge base**.

> Turning research queries into verified, searchable intelligence through workflow automation and AI agents.

## Overview

The Autonomous AI Research Agent is an end-to-end AI automation project demonstrating how **n8n** workflow orchestration, external REST APIs, Large Language Models (LLMs), human approval gates, and Retrieval-Augmented Generation (RAG) work together—without any external orchestration framework.

The system accepts queries either manually or via an **authenticated `POST` Webhook API**, fetches **Wikipedia** and **Hacker News** data in parallel, synthesizes structured JSON using **Groq**, deepens the analysis via a tool-calling **AI Agent**, returns the JSON response immediately, pauses for **cryptographically signed human approval**, and embeds **only approved reports** into a **Vector Store** for interactive **RAG chat**.

## Architecture

```mermaid
flowchart TD
    A([Manual Trigger]) --> B[Edit Fields]
    W([Webhook POST + Header Auth]) --> C[Code in JavaScript]
    B --> C

    C --> D[HTTP Request: Wikipedia API]
    C --> H[HN Req: Hacker News API]

    D -->|Error| ERR[API Error Handler]
    D --> E{IF: Results > 0?}
    E -->|False| G[Edit Fields 2: No Results Fallback]
    E -->|True| F[Split Out]
    F --> I[Edit Fields 1: Clean JSON & Strip HTML]
    I --> J[Aggregate]

    H --> O[HN Search: Clean JS Hits]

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

    N --> RW[Respond to Webhook: JSON]
    RW --> WT[Wait: Signed Approval Form]
    WT --> AP{If1: Approved?}

    AP -->|False| REJ[Rejected Node]
    REJ -.->|Revision Loop| N

    AP -->|True| PREP[Prepare RAG Document]
    PREP --> VS[(Simple Vector Store: Insert)]
    VS --- EMB1[Embeddings Google Gemini]
    VS --- DL[Default Data Loader]
    DL --- TS[Recursive Character Text Splitter]

    CT([When chat message received]) --> RAG[Rag Chat Again: AI Agent]
    RAG --- QM3[Groq Chat Model]
    RAG --- MEM2[Simple Memory]
    RAG --- KB[(research_kb Tool: Retrieve)]
    KB --- EMB2[Embeddings Google Gemini]
```

### Workflow Layers

- **Input & API Layer:** Dual trigger via `Manual Trigger` (`Edit Fields`) and authenticated `Webhook` (`POST /research-engine`, `Header Auth: x-api-key`), normalized by `Code in JavaScript` (`raw.body ?? raw`).
- **Parallel Data Collection:** Simultaneous `GET` calls to the **Wikipedia MediaWiki API** (with `User-Agent` header) and **Hacker News Algolia Search API**.
- **Reliability & Transformation Layer:** `Retry On Fail`, `On Error: Continue (using error output)`, `IF` empty-result guard, `Split Out`, HTML-stripping `Edit Fields`, `Aggregate`, and `Merge` (`Combine by Position`).
- **AI Synthesis Layer:** `Basic LLM Chain` with **Groq**, `System` prompt rules, and `Structured Output Parser` (with auto-fix wired to Groq).
- **Routing & Agentic Layer:** `Switch` routes by `difficulty` (`Beginner`, `Intermediate`, `Advanced`) to a tool-calling **`AI Agent`** equipped with `Simple Memory` (composite session key) and a custom **`wikipedia_search`** `HTTP Request` Tool (`$fromAI`).
- **Response & Human-in-the-Loop Layer:** `Respond to Webhook` returns the JSON report immediately before `Wait` (`Resume: On Form Submitted`) pauses with 0% CPU for human review (`Approve` / `Reject` + `Reviewer Notes`).
- **RAG Ingestion Layer (`If1 → true`):** `Prepare RAG Document` → `Default Data Loader` → `Recursive Character Text Splitter` (`500` chars, `50` overlap) → **Google Gemini Embeddings** → `Simple Vector Store` (`approved_research_kb`).
- **RAG Retrieval & Chat Layer (Standalone):** `Chat Trigger` → `Rag Chat Again` (`AI Agent`) → `research_kb` (`Retrieve Documents as Tool`, `Limit: 4`, matching **Google Gemini Embeddings**).

## Tech Stack

| Technology | Purpose |
|---|---|
| **n8n (Docker)** | End-to-end workflow orchestration (`n8n_data` volume persistence) |
| **JavaScript (`Code` node)** | Dual-trigger normalization, HTML cleanup, HN shaping |
| **Groq (`llama-3.3-70b-versatile`)** | Fast LLM inference, structured JSON generation, and tool calling |
| **AI Agent (`Basic LLM Chain` + `AI Agent`)** | Multi-stage synthesis and autonomous ReAct tool-calling loop |
| **Structured Output Parser** | Schema-enforced JSON responses with auto-fix |
| **Google Gemini Embeddings** | Semantic vector embeddings for RAG ingestion & retrieval |
| **Simple Vector Store** | In-memory vector database (`approved_research_kb`) |
| **Recursive Character Text Splitter** | Document chunking (`500` size, `50` overlap) |
| **Wikipedia & Hacker News APIs** | Parallel encyclopedic + tech-discussion data sources |
| **Webhook & Respond to Webhook** | Authenticated `POST` REST API endpoint (`Header Auth`) |
| **Wait (Form Submitted)** | Human-in-the-loop approval with signed `?signature=` links |
| **Simple Memory** | Session-scoped conversational context |

## Current Features

- [x] Dual-trigger execution (`Manual Trigger` + `POST` Webhook)
- [x] Webhook authentication (`Header Auth` with `x-api-key`)
- [x] Live JSON API response (`Respond to Webhook`)
- [x] Parallel multi-source collection (**Wikipedia + Hacker News**)
- [x] JavaScript data transformation & HTML tag stripping
- [x] Conditional branching (`IF` and `Switch` by difficulty)
- [x] Data splitting, aggregation, and parallel `Merge` (`Combine by Position`)
- [x] Workflow error handling (`Retry On Fail`, error output branch, empty-result fallback)
- [x] Groq LLM integration with `System` prompt separation
- [x] `Structured Output Parser` with auto-fix
- [x] Autonomous `AI Agent` with custom `$fromAI` tool (`wikipedia_search`)
- [x] Rate-limit guardrails (`Max Iterations: 3`, prompt tool budget, payload limits)
- [x] `Simple Memory` with composite session keys (`requested_by_topic`)
- [x] Human-in-the-loop approval (`Wait` signed form + `Approve` / `Reject` branching)
- [x] Automated RAG ingestion of **approved-only** reports (`500` / `50` chunking + Gemini Embeddings)
- [x] Interactive RAG chat assistant (`Chat Trigger` + `research_kb` retrieval tool)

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

### Hacker News Cleanup (`HN Search`)
```javascript
const hits = $input.first().json.hits || [];
const hn_articles = hits.map(h => ({
  title: h.title,
  url: h.url || `https://news.ycombinator.com/item?id=${h.objectID}`,
  points: h.points ?? 0,
  comments: h.num_comments ?? 0,
}));
return [{ json: { hn_articles } }];
```

### HTML Snippet Cleanup (`Edit Fields 1`)
```javascript
{{ $json.snippet.replace(/<[^>]*>/g, '') }}
```

### Testing the Authenticated Webhook (`cmd`)
```cmd
curl -X POST "http://localhost:5678/webhook-test/research-engine" -H "x-api-key: YOUR_SECRET_KEY" -H "Content-Type: application/json" -d "{\"topic\":\"Agentic AI\",\"difficulty\":\"Intermediate\",\"requested_by\":\"Shivam\"}"
```

## Debugging Lessons Learned

| Issue | Root Cause | Fix |
|---|---|---|
| Wikipedia returned HTML (`MediaWiki API result`) | Missing `format=json` (defaults to `jsonfm`) | Add `format=json` query parameter |
| `Unrecognized parameters: list_` | Trailing space in parameter name `"list "` | Retype `list` without trailing spaces |
| HN Search returned `hits: []` (`query=%7B%7B...`) | `query` left in **Fixed** mode | Switch `query` to **Expression** |
| `Aggregate` returned empty `[]` | Mode left on `Individual Fields` | Set to `All Item Data (Into a Single List)` |
| Built-in Wikipedia tool failed (`Network response was not ok`) | Missing `User-Agent` header | Replace with custom `HTTP Request` Tool + `User-Agent` |
| `attempted to call tool 'HTTP.Request1'` | Space in tool node name + model validation | Rename tool to `wikipedia_search` + use `llama-3.3-70b-versatile` |
| Groq `OTPM: Limit 1000` / runaway loop | Agent looping tool calls back-to-back | Add `Max Iterations: 3`, prompt cap, lower `srlimit` |
| `Edit Fields is unexecuted` on Webhook run | Webhook bypasses `Edit Fields` | Reference `$('Code in JavaScript').first().json.requested_by` |
| `Simple Memory` error in RAG Chat | Copied `Define below` expression | Change Session ID to `Connected Chat Trigger Node` |
| Part A triggered `Chat Trigger` | Green wire connected into trigger | Remove wire; share data via `approved_research_kb` key |

## Golden Rule of RAG

> **Your `Memory Key` (`approved_research_kb`) and `Embedding Model` (`Embeddings Google Gemini`) in Retrieval (`research_kb`) MUST match Ingestion identically.** Otherwise query vectors and stored document vectors live in incompatible spaces.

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

- **n8n** instance (self-hosted via Docker or n8n Cloud)
- **Groq API key** (for LLM chains & AI Agents)
- **Google Gemini API key** (for RAG embeddings — Groq does not provide an embeddings endpoint)
- Basic understanding of REST APIs and JSON

### Installation

1. Clone the repository:

```bash
git clone https://github.com/shivampatra2027/autonomous-ai-research-agent.git
```

2. Open your n8n instance (`http://localhost:5678`).
3. Import the workflow JSON file from `workflows/`.
4. Configure your **Groq**, **Google Gemini**, and **Webhook Header Auth** (`x-api-key`) credentials securely inside n8n.
5. Run the workflow via **Manual Trigger** or **`POST` Webhook**, approve a report via the **`Wait`** form to populate `approved_research_kb`, and query it via **`Open Chat`**.

> **Important:** API credentials are never committed to this repository. Note that `Simple Vector Store` is in-memory and resets when the Docker container restarts.

## Future Improvements

- [ ] Replace `Simple Vector Store` with a persistent vector database (**Qdrant**, **Pinecone**, or **PGVector**)
- [ ] Add a max-retry counter on the `Rejected Node → AI Agent` revision loop
- [ ] Wire `No Results Fallback` and `API Error Handler` to `Respond to Webhook` so callers never hang
- [ ] Add citation-by-citation source verification against original Wikipedia extracts
- [ ] Deploy n8n to a cloud VPS with HTTPS for 24/7 public Webhook access
- [ ] Add execution monitoring, latency tracking, and LLM token cost tracking

## Learning Objectives

- [x] Workflow orchestration & item-based data flow
- [x] REST APIs, parallel calls, authentication, and Webhooks
- [x] Error handling, retries, and rate-limit guardrails
- [x] AI Agent orchestration, tool calling (`$fromAI`), and memory
- [x] Structured AI outputs (`Structured Output Parser`)
- [x] Human-in-the-loop approval workflows (`Wait` node)
- [x] End-to-end native RAG (chunking, embeddings, vector retrieval)

## Project Status

**Status:** Levels 1–4 Complete (Actively Evolving Toward Persistent Production Deployment)

## Author

**Shivam Patra**

- GitHub: [@shivampatra2027](https://github.com/shivampatra2027)
- LinkedIn: [shivampatra49](https://www.linkedin.com/in/shivampatra49/)

---

*Built with curiosity, automation, and the belief that What if it works?*

<img width="1479" height="337" alt="image" src="https://github.com/user-attachments/assets/af8b6bd4-207b-4161-aaa5-aa2d8f0fd5a3" />
<img width="803" height="135" alt="image" src="https://github.com/user-attachments/assets/78f9930a-278d-496a-bd67-68085bc8aa38" />

If you find this project interesting, consider giving the repository a star!
