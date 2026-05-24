# ShadowTrace

**Sandboxed AI Execution Environment with Action Audit Logs**

A full-stack LLM/ML platform that lets you run Claude AI agents in an isolated sandbox,
with every action — every prompt, tool call, token, and error — persisted to an audit log
in real time.

```
┌──────────────────────────────────────────────────────────────────────┐
│  ShadowTrace Architecture                                            │
│                                                                      │
│  ┌────────────────┐     ┌──────────────────┐     ┌───────────────┐  │
│  │  React 18 UI   │────▶│ FastAPI Backend  │────▶│ Anthropic API │  │
│  │  (Vite + CSS   │     │ (Python 3.12)    │     │ claude-sonnet │  │
│  │   Modules)     │◀────│                  │◀────│ web_search    │  │
│  └────────────────┘     └────────┬─────────┘     └───────────────┘  │
│         NDJSON stream            │                                   │
│         (streaming audit)        ▼                                   │
│                         ┌────────────────┐                          │
│                         │  SQLite (WAL)  │                          │
│                         │  users         │                          │
│                         │  sessions      │                          │
│                         │  messages      │                          │
│                         │  executions    │                          │
│                         │  audit_log     │                          │
│                         │  tool_calls    │                          │
│                         │  sandbox_pols  │                          │
│                         └────────────────┘                          │
│                                  │                                   │
│                         ┌────────▼────────┐                         │
│                         │ Docker Sandbox  │                         │
│                         │ --network=none  │                         │
│                         │ --memory=128m   │                         │
│                         │ --cpus=0.5      │                         │
│                         └─────────────────┘                         │
└──────────────────────────────────────────────────────────────────────┘
```

---

## Features

### AI / LLM
- **Real Claude API** — calls `claude-sonnet-4` with configurable temperature, max tokens, system prompt
- **Agentic tool loop** — Claude can call `web_search` natively; tool results are fed back automatically until `stop_reason` is not `tool_use`
- **3 agent personas** — Analyst, Code Agent, Critic — each with scoped system prompts
- **Streaming NDJSON** — every event streamed from backend to frontend in real time

### Prompt Engineering
- **Prompt Injection Guard** — 15+ regex patterns scoring injection risk (0–1); blocks above threshold
- **Configurable system prompts** — per-agent defaults, editable per-session
- **Temperature & token control** — live sliders in the UI

### Sandboxing
- **Docker code execution** — `run_code` tool runs Python/Node in isolated containers with `--network=none`, memory/CPU limits, read-only FS
- **Fallback sandbox** — if Docker is unavailable, a restricted `exec()` environment with safe builtins only
- **Tool policy engine** — per-user allow/deny for each tool; `network_raw` permanently blocked
- **Path traversal prevention** — `file_io` tool validates all paths

### Audit & Observability
- **Full audit log** — every HTTP request, LLM call, tool invocation, injection check, and error stored in SQLite
- **Real-time audit pane** — expandable entries with token counts, latency, model metadata
- **Aggregate stats** — total calls, input/output tokens, average latency, blocked events
- **CSV/NDJSON export** — download full audit logs

### Auth & Multi-User
- **Registration + login** — hashed passwords, bearer tokens stored in SQLite
- **Token TTL** — 7-day sessions, server-side revocation on logout
- **Rate limiting** — 60 req/min general, 20 req/min for execution endpoints
- **Per-user data isolation** — sessions, messages, audit logs, tool policies all scoped to user

---

## Quick Start (Local Dev)

### Prerequisites
- Python 3.12+
- Node.js 20+
- (Optional) Docker Desktop — for sandboxed code execution

### 1. Clone & configure

```bash
git clone <repo>
cd shadowtrace
cp .env.example .env
# Edit .env and add your ANTHROPIC_API_KEY
```

### 2. Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
uvicorn main:app --reload --port 8000
```

The API starts at `http://localhost:8000`.
Interactive docs: `http://localhost:8000/docs`

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend starts at `http://localhost:5173` (proxies `/api/*` to FastAPI).

---

## Docker Compose (Production)

```bash
cp .env.example .env
# Add ANTHROPIC_API_KEY to .env

docker compose up --build
```

- Frontend: `http://localhost:5173`
- Backend API: `http://localhost:8000`
- Docs: `http://localhost:8000/docs`

---

## API Reference

All endpoints require `Authorization: Bearer <token>` except `/api/auth/*`.

### Auth

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/auth/register` | Create account → returns token |
| POST | `/api/auth/login` | Login → returns token |
| POST | `/api/auth/logout` | Revoke current token |
| GET  | `/api/auth/me` | Current user info |

### Sessions

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/sessions/` | Create session (`agent`, `title`) |
| GET  | `/api/sessions/` | List user sessions |
| GET  | `/api/sessions/{id}` | Session + messages |
| DELETE | `/api/sessions/{id}` | Delete session |

### Executions

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/executions/run` | **Core** — run prompt, returns streaming NDJSON |
| GET  | `/api/executions/{id}` | Execution details |
| GET  | `/api/executions/session/{id}` | Session execution history |

**Streaming response format** (one JSON object per line):
```jsonc
{"type": "audit",       "action": "llm_call",    "label": "...", "meta": {...}}
{"type": "message",     "role": "assistant",      "content": "...", "tokens": 42}
{"type": "tool",        "tool_name": "web_search","input": {...},  "blocked": false}
{"type": "tool_result", "tool_name": "web_search","result": "..."}
{"type": "error",       "message": "..."}
{"type": "done",        "execution_id": "uuid"}
```

### Audit

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/audit/?session_id=&action=&severity=&limit=&offset=` | Paginated log |
| GET | `/api/audit/stats?session_id=` | Aggregate counts |
| GET | `/api/audit/export?fmt=csv` | Download CSV or NDJSON |
| DELETE | `/api/audit/{id}` | Admin: delete entry |

### Tools

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/tools/policies` | User sandbox policies |
| PUT | `/api/tools/policies` | Update policy (`tool_name`, `allowed`, `max_calls`) |
| GET | `/api/tools/calls` | Recent tool calls |
| GET | `/api/tools/stats` | Tool usage stats |

---

## Project Structure

```
shadowtrace/
├── backend/
│   ├── main.py                  # FastAPI app + middleware wiring
│   ├── database.py              # SQLite schema + init
│   ├── requirements.txt
│   ├── Dockerfile
│   ├── routers/
│   │   ├── auth.py
│   │   ├── executions.py        # Core streaming execution endpoint
│   │   ├── audit.py
│   │   ├── sessions.py
│   │   └── tools.py
│   ├── services/
│   │   ├── auth_service.py      # Register/login/token management
│   │   ├── execution_service.py # LLM loop, tool dispatch, DB writes
│   │   ├── prompt_guard.py      # Injection detection
│   │   ├── sandbox.py           # Docker/restricted code execution
│   │   ├── audit_service.py
│   │   ├── session_service.py
│   │   └── tool_service.py
│   ├── models/
│   │   └── schemas.py           # Pydantic request/response models
│   └── middleware/
│       ├── audit_middleware.py  # HTTP request logging
│       └── rate_limit.py        # Sliding-window rate limiter
│
├── frontend/
│   ├── index.html
│   ├── vite.config.js
│   ├── package.json
│   ├── nginx.conf               # Production SPA + proxy config
│   ├── Dockerfile
│   └── src/
│       ├── main.jsx
│       ├── App.jsx              # Router + auth guard
│       ├── index.css            # CSS variables + global reset
│       ├── lib/
│       │   └── api.js           # Typed API client + streamExecution()
│       ├── hooks/
│       │   └── useAuth.jsx      # Auth context
│       ├── pages/
│       │   ├── AuthPage.jsx
│       │   ├── AuthPage.module.css
│       │   ├── MainLayout.jsx   # Root app state + execution orchestration
│       │   └── MainLayout.module.css
│       └── components/
│           ├── Topbar.jsx/css
│           ├── Sidebar.jsx/css  # Agent + session management
│           ├── ChatArea.jsx/css # Message rendering
│           ├── InputBar.jsx/css # Prompt config + submission
│           ├── AuditPane.jsx/css# Live audit log
│           └── ToolsModal.jsx/css # Sandbox policy editor
│
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## Sandbox Tool Policies

| Tool | Default | Notes |
|------|---------|-------|
| `web_search` | ✅ Allowed | Native Anthropic API tool |
| `run_code` | ✅ Allowed | Docker sandbox (no network, 128MB RAM, 15s timeout) |
| `memory_store` | ✅ Allowed | Session-scoped key-value store |
| `file_io` | ✅ Allowed | Temp workspace, no path traversal |
| `network_raw` | ❌ Blocked | **Permanently blocked, cannot be enabled** |

---

## Prompt Injection Detection

The `PromptGuard` service scans every prompt against 15+ regex patterns across 5 categories:

- `instruction_override` — "ignore all previous instructions"
- `role_hijack` — "act as X with no limits"
- `jailbreak_keyword` — "DAN mode", "jailbreak"
- `prompt_extraction` — "reveal your system prompt"
- `sandbox_escape` — "bypass the sandbox"
- `token_smuggling` — `<|im_start|>`, `[INST]`, `###System:`

Risk score 0–1. Blocked if score ≥ 0.75. All checks are logged to the audit trail.

---

## Tech Stack

| Layer | Tech |
|-------|------|
| Frontend | React 18, React Router, Vite, CSS Modules |
| Backend | Python 3.12, FastAPI, Uvicorn |
| Database | SQLite (WAL mode) via aiosqlite |
| LLM | Anthropic Claude Sonnet 4 |
| Sandboxing | Docker (python:3.11-slim / node:20-slim) |
| Auth | Bearer tokens (SHA-256+salt, SQLite-stored) |
| Streaming | NDJSON over HTTP (no WebSocket needed) |
| Production | Docker Compose + Nginx reverse proxy |
