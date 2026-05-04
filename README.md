# Multi-Agent Research Assistant

A production-ready AI research pipeline that accepts a natural-language question, autonomously searches the web, retrieves full document content, and synthesizes a cited answer — all streamed live to a React UI.

---

## Architecture overview

```
┌─────────────────────────────────── Browser ─────────────────────────────────────┐
│  React 19 + Vite 6 + TailwindCSS 4                                              │
│  ┌────────────┐  POST /api/research  ┌──────────────────────────────────────┐   │
│  │ QueryInput │ ─────────────────►  │ SSE stream (agent_update / result)   │   │
│  └────────────┘                     └──────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────────┘
                                              │ Server-Sent Events
                                              ▼
┌──────────────────────────── FastAPI (uvicorn) ──────────────────────────────────┐
│  POST /api/research → EventSourceResponse                                       │
│  graph.astream_events() → "running" + "done" SSE for every LangGraph node      │
└─────────────────────────────────────────────────────────────────────────────────┘
                                              │
                                              ▼
┌──────────────────────── LangGraph StateGraph ───────────────────────────────────┐
│                                                                                  │
│   START                                                                          │
│     │                                                                            │
│     ▼                                                                            │
│  ┌──────────┐  hard rules + Gemini 3.1 Pro                                      │
│  │supervisor│ ────────────────────────────────────────────────┐                 │
│  └──────────┘                                                  │                 │
│       │                          ┌─────────────────────────┐  │                 │
│  ┌────┴──────────┐               │  conditional routing     │  │                 │
│  │               │               │  • no search results     │  │                 │
│  ▼               ▼               │    → search              │  │                 │
│ ┌──────┐    ┌─────────┐         │  • no retrieved docs     │  │                 │
│ │search│    │retrieval│         │    → retrieval            │  │                 │
│ └──┬───┘    └────┬────┘         │  • has data → LLM route  │  │                 │
│    │             │               │  • iteration ≥5          │  │                 │
│    └──► supervisor ◄─────────────┘    → summarization       │  │                 │
│                                                              │  │                 │
│                            ┌─────────────────────────────┐  │  │                 │
│                            │      summarization           │◄─┘  │                 │
│                            └──────────────┬──────────────┘      │                 │
│                                           │                      │                 │
│                                          END ◄───────────────────┘                 │
└──────────────────────────────────────────────────────────────────────────────────┘
         │ StdioServerParameters         │ StdioServerParameters
         ▼                               ▼
  ┌─────────────┐                 ┌───────────────┐
  │ MCP Search  │  subprocess     │ MCP Retrieval │  subprocess
  │  Server     │  (stdio)        │    Server     │  (stdio)
  │ Tavily API  │                 │ httpx + BS4   │
  └─────────────┘                 └───────────────┘
```

### Node responsibilities

| Node | Framework | What it does |
|------|-----------|-------------|
| **supervisor** | LangChain + Gemini 3.1 Pro | Routes work using hard rules first (no search results → search; no docs → retrieval; iteration cap → summarize). Falls back to LLM only when data is available and the route is ambiguous. |
| **search** | Google ADK `LlmAgent` + MCP | Spawns the MCP search server subprocess; Gemini calls `web_search` tool (Tavily); returns JSON array of `{title, url, content, score}` results. |
| **retrieval** | Google ADK `LlmAgent` + MCP | Takes top 3 URLs from `search_results`; spawns the MCP retrieval server subprocess; Gemini calls `fetch_url` tool; returns full cleaned page text. |
| **summarization** | Google ADK `LlmAgent` | Pure LLM node (no tools). Receives the full search + retrieval context and synthesises a cited Markdown answer. Builds a deduplicated `sources` list. |

---

## Tech stack — why each piece is used

| Technology | Version | Role | Why it's required |
|-----------|---------|------|------------------|
| **Python** | ≥ 3.12 | Runtime | Required by LangGraph / ADK type features and modern asyncio |
| **LangGraph** | 1.1.x | Agent orchestration | Provides `StateGraph` with automatic state merging (`add_messages`), conditional edges, `MemorySaver` checkpointing, and `astream_events` for real-time streaming |
| **Google ADK** (`google-adk`) | 1.32.x | Sub-agent execution | Production-grade `LlmAgent` + `Runner` + `InMemorySessionService`; manages ADK sessions, tool-call loops, and safety filters around Gemini |
| **Gemini 3.1 Pro Preview** | `gemini-3.1-pro-preview` | LLM backbone | Latest Google model (May 2026); used for all three decision-making roles |
| **MCP** (`mcp`) | 1.27.x | Tool protocol | Model Context Protocol over stdio; allows Gemini (via ADK) to call external tools as typed JSON RPCs without custom glue code |
| **Tavily** (`tavily-python`) | 0.7.x | Web search | Returns scored, filtered search results with content snippets; far more reliable for agent use than raw Google/Bing APIs |
| **httpx + BeautifulSoup4** | — | URL fetching | Async HTTP client + HTML parser to produce clean text from arbitrary web pages inside the retrieval MCP server |
| **FastAPI** | 0.136.x | REST / SSE server | Async, typed, and has first-class `StreamingResponse` / SSE support via `sse-starlette` |
| **sse-starlette** | 3.4.x | Server-Sent Events | Wraps an async generator as a proper `text/event-stream` response so React can live-stream events |
| **pydantic-settings** | 2.14.x | Config management | Reads `.env` into a validated `Settings` object; gives type-safe access to every config value |
| **React 19** | 19.1 | UI framework | Concurrent features + `useCallback` / `useRef` for precise streaming state management |
| **Vite 6** | 6.3 | Frontend bundler | Instant HMR; built-in proxy to forward `/api` calls to FastAPI during development |
| **TailwindCSS 4** | 4.1 | Styling | CSS-first config (`@theme {}` in CSS); zero config files; utility classes for the agent pipeline UI |
| **uv** | 0.11.x | Python package manager | Ultra-fast lockfile-based installs; replaces pip + venv in one tool |

---

## Project structure

```
multi-agent-research/
├── backend/
│   ├── pyproject.toml          # Dependencies + hatchling build config
│   ├── uv.lock                 # Locked dependency graph (153 packages)
│   ├── .env.example            # Template — copy to .env and fill in keys
│   ├── Dockerfile              # Production container (python:3.12-slim)
│   └── src/
│       ├── config.py           # pydantic-settings Settings model
│       ├── graph/
│       │   ├── builder.py      # Builds + compiles the LangGraph StateGraph
│       │   └── state.py        # AgentState TypedDict (shared across all nodes)
│       ├── agents/
│       │   ├── supervisor.py   # Router node — hard rules + LLM fallback
│       │   ├── search_agent.py # ADK LlmAgent + MCP web search
│       │   ├── retrieval_agent.py  # ADK LlmAgent + MCP URL fetcher
│       │   └── summarization_agent.py  # ADK LlmAgent — synthesis
│       ├── mcp_servers/
│       │   ├── search_server.py    # Runs as subprocess; exposes web_search tool
│       │   └── retrieval_server.py # Runs as subprocess; exposes fetch_url tool
│       └── api/
│           ├── main.py         # FastAPI app + CORS + env propagation
│           ├── routes.py       # /api/research SSE endpoint (astream_events)
│           └── schemas.py      # Pydantic request/response models
├── frontend/
│   ├── package.json            # React 19, Vite 6, TailwindCSS 4
│   ├── vite.config.ts          # Dev proxy: /api → localhost:8000
│   ├── Dockerfile              # Multi-stage: build → nginx:alpine
│   ├── nginx.conf              # SSE-aware nginx config (no buffering)
│   └── src/
│       ├── index.css           # @import "tailwindcss" + @theme tokens
│       ├── App.tsx             # Root component
│       ├── hooks/useResearch.ts # All streaming state management
│       ├── lib/api.ts          # streamResearch() async generator (SSE client)
│       └── components/
│           ├── QueryInput.tsx      # Submit / Cancel button
│           ├── AgentStatus.tsx     # Live pipeline progress (pending→running→done)
│           ├── ResultDisplay.tsx   # react-markdown rendered answer
│           └── SourceList.tsx      # Cited source cards
├── docker-compose.yml          # Local full-stack run (backend + frontend)
└── deploy/
    └── cloudbuild.yaml         # GCP Cloud Build CI/CD pipeline
```

---

## Environment variables

All configuration is loaded by `pydantic-settings` from `backend/.env`.

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `GOOGLE_API_KEY` | ✅ | — | Gemini API key from [Google AI Studio](https://aistudio.google.com/). Used by both the LangChain supervisor and ADK agents. |
| `TAVILY_API_KEY` | ✅ | — | Tavily search API key from [tavily.com](https://tavily.com/). Used by the MCP search server subprocess. |
| `ENVIRONMENT` | ❌ | `development` | `development` or `production` |
| `PORT` | ❌ | `8000` | FastAPI listen port |
| `CORS_ORIGINS` | ❌ | `http://localhost:5173` | Comma-separated allowed origins for CORS. Update with your production frontend URL. |
| `MODEL` | ❌ | `gemini-3.1-pro-preview` | Gemini model identifier. Override with a cheaper model (e.g. `gemini-2.0-flash`) for testing. |

> **Why does `api/main.py` explicitly call `os.environ.setdefault("GOOGLE_API_KEY", ...)`?**  
> `pydantic-settings` reads env vars into Python dataclass fields but does NOT write them back to the OS environment. Google ADK's `LlmAgent` internally uses the `google-genai` SDK which reads `GOOGLE_API_KEY` from `os.environ`. Without the explicit `setdefault`, all ADK agents would fail silently with an authentication error.

---

## Local setup — step by step

### Prerequisites

| Tool | Version | Install |
|------|---------|---------|
| Python | ≥ 3.12 | [python.org](https://www.python.org/downloads/) |
| uv | ≥ 0.4 | `pip install uv` |
| Node.js | ≥ 20 | [nodejs.org](https://nodejs.org/) |
| API keys | — | Google AI Studio + Tavily |

### 1 — Clone and configure

```bash
git clone <repo-url>
cd multi-agent-research
```

```bash
cp backend/.env.example backend/.env
```

Open `backend/.env` and fill in your API keys:

```env
GOOGLE_API_KEY=your_real_key_here
TAVILY_API_KEY=your_real_key_here
```

### 2 — Backend

```bash
cd backend
uv sync          # creates .venv and installs all 153 locked packages
```

Start the development server:

```bash
uv run uvicorn src.api.main:app --reload --port 8000
```

Verify:

```bash
curl http://localhost:8000/health
# → {"status":"ok"}
```

### 3 — Frontend

```bash
cd frontend
npm install
npm run dev      # starts Vite on http://localhost:5173
```

Open `http://localhost:5173` in your browser.

The Vite config proxies all `/api/*` requests to `http://localhost:8000`, so no CORS issues during development.

---

## How a request flows end-to-end

```
1. User types a question in QueryInput and clicks Search.

2. useResearch.run(query) creates an AbortController and calls
   streamResearch(query, signal) — an async generator.

3. api.ts POSTs {"query": "..."} to /api/research.

4. FastAPI receives the request and calls graph.astream_events().
   LangGraph begins executing the StateGraph.

5. For every node execution, LangGraph emits:
   • on_chain_start  → SSE: event:agent_update  data:{"agent":"search","status":"running"}
   • on_chain_end    → SSE: event:agent_update  data:{"agent":"search","status":"done"}

6. The React hook updates the AgentStatus component in real time.
   Users see each step of the pipeline animate from pending → running → done.

7. When the summarization node finishes (on_chain_end), the route also
   extracts event["data"]["output"] and emits:
   SSE: event:result  data:{"answer":"...markdown...","sources":[...]}

8. The hook sets result state → ResultDisplay renders the Markdown answer
   via react-markdown. SourceList renders the cited sources.

9. SSE: event:done signals the stream is complete. The generator returns.
```

### LangGraph state across nodes

Every node reads from and writes to `AgentState` (a TypedDict). LangGraph merges state updates automatically using the `add_messages` reducer for `messages` and a last-write-wins strategy for all other fields:

```
supervisor       → sets next_agent, increments iteration
search           → adds to search_results, appends AIMessage
retrieval        → adds to retrieved_documents, appends AIMessage
summarization    → sets final_answer and sources
```

### MCP servers as subprocesses

The search and retrieval MCP servers are **not** imported as Python modules. They run as separate processes connected by stdin/stdout (the MCP stdio transport). ADK's `McpToolset` with `StdioServerParameters` handles:

- Spawning `sys.executable search_server.py` as a subprocess
- Speaking the MCP JSON-RPC protocol over the subprocess's stdio
- Translating MCP tool results back into ADK tool-call responses for the `LlmAgent`

This design means each tool server is completely isolated: crashes or hangs in one server don't affect the others.

---

## Docker Compose (local full-stack)

```bash
# From the project root
docker compose up --build
```

- Backend: `http://localhost:8000`
- Frontend: `http://localhost:5173` (nginx on port 80, exposed as 5173)

The `backend` service mounts `./backend/src` as a read-only volume so code changes reflect without rebuilding. The `env_file` points to `./backend/.env`.

---

## GCP Cloud Run deployment

### Prerequisites

- GCP project with billing enabled
- APIs: Cloud Run, Cloud Build, Artifact Registry, Secret Manager
- Secrets `google-api-key` and `tavily-api-key` created in Secret Manager

### Setup secrets

```bash
echo -n "your_key" | gcloud secrets create google-api-key --data-file=-
echo -n "your_key" | gcloud secrets create tavily-api-key --data-file=-
```

### Trigger build

```bash
gcloud builds submit --config deploy/cloudbuild.yaml \
  --substitutions=SHORT_SHA=$(git rev-parse --short HEAD)
```

Cloud Build will:
1. Build `research-backend` Docker image → push to GCR
2. Deploy to Cloud Run (`us-central1`, 2 CPU / 2 GiB, 0→10 instances)
3. Inject `GOOGLE_API_KEY` and `TAVILY_API_KEY` from Secret Manager at runtime
4. Build `research-frontend` Nginx image → push to GCR
5. Deploy to Cloud Run (`us-central1`, 1 CPU / 512 MiB)

After deployment, update `CORS_ORIGINS` on the backend service with the frontend Cloud Run URL:

```bash
gcloud run services update research-backend \
  --region us-central1 \
  --update-env-vars CORS_ORIGINS=https://your-frontend-url.run.app
```

### How API keys flow in production

```
Secret Manager
  google-api-key ──► Cloud Run env var GOOGLE_API_KEY
  tavily-api-key ──► Cloud Run env var TAVILY_API_KEY
                            │
                            ▼
                     pydantic-settings
                     reads from os.environ
                            │
                            ▼
                     settings.google_api_key
                            │
                     os.environ.setdefault(...)   ← main.py
                            │
                            ▼
              google-genai SDK / ADK LlmAgent
```

---

## Running tests

```bash
cd backend
uv run pytest -v
```

Tests live in `backend/tests/` (not yet populated — add your own fixtures using `pytest-asyncio` which is included in dev dependencies).

---

## Common issues

### `ValidationError: 2 validation errors for Settings`
The `.env` file is missing or has empty values.  
→ Copy `backend/.env.example` to `backend/.env` and fill in both API keys.

### `McpToolset` fails to start the subprocess
The MCP server path is resolved relative to the agent file. If you move files around, check `_resolve_server_path()` in each agent.

### SSE stream closes immediately with no events
The `GOOGLE_API_KEY` env var is likely missing. Check `backend/.env` and restart uvicorn.

### Frontend shows all agents as "pending" with no animation
The backend is not running, or the Vite proxy cannot reach `http://localhost:8000`. Check that the backend is running and port 8000 is free.

### Gemini model not found
`gemini-3.1-pro-preview` requires Gemini API access. If you get a 404, switch to a GA model in `.env`:
```env
MODEL=gemini-2.0-flash
```

---

## Key design decisions

**Why LangGraph instead of plain asyncio?**  
LangGraph provides automatic state merging via reducers, a declarative graph structure, built-in `MemorySaver` for conversational memory across requests (via `thread_id`), and first-class streaming via `astream_events`. Writing the same loop in asyncio would require significant boilerplate.

**Why Google ADK instead of plain LangChain tool-calling?**  
ADK owns the tool-call loop: it retries, manages session context, handles safety filters, and integrates natively with MCP toolsets. Using plain LangChain `Tool` wrappers would mean re-implementing this loop manually.

**Why MCP for tools instead of direct function calls?**  
MCP tool servers run as separate processes, providing hard isolation. They speak a typed JSON-RPC protocol, so the LLM agent gets precise tool schemas without wrapping Python functions. It also means the MCP servers can be replaced or extended without touching the agent code.

**Why Server-Sent Events instead of WebSockets?**  
The data flow is strictly one-direction (server → browser). SSE is simpler, proxied correctly by nginx with `X-Accel-Buffering: no`, and supported natively in browsers without a library. WebSockets would add bidirectional complexity that isn't needed here.
