# Architecture & Decisions

## Agents & orchestration

Four specialist agents behind a lightweight Supervisor (`app/orchestration/supervisor.py`):

- **Intent Agent** (`app/agents/intent_agent.py`) — LCEL chain,
  `prompt | llm.with_structured_output(IntentResult)`, routed to **Ollama/llama3.1**.
  Classification is cheap, high-volume, low-stakes work, so it runs on the free
  local model — this is the real cost-based routing story the dashboard shows
  (Ollama calls cost $0). Falls back to `chit_chat` on any error, so a flaky
  local-model output never hard-fails a request.
- **Hotel Search Agent** (`app/agents/search_agent.py`) — Claude extracts
  structured search params from natural language; the actual search is a
  deterministic SQLAlchemy query. No agent loop — a single deterministic action
  doesn't need one.
- **Reservation Agent** (`app/agents/reservation_agent.py`) — a genuine
  tool-calling agent, because booking is multi-step and conditional (check
  availability → maybe ask for missing info → hold → confirm; or modify; or
  cancel). Bound tools also include `ask_policy_question` (the Knowledge Agent),
  so a guest can ask "does this hotel allow pets?" mid-booking without leaving
  the flow.
- **Knowledge Agent** (`app/agents/knowledge_agent.py`) — not its own reasoning
  loop; a thin adapter over `app/rag/query_engine.py`'s retrieval+synthesis
  function, exposed as one `@tool` so it's usable both standalone (pure FAQ
  questions, via the Supervisor) and bound into the Reservation Agent's toolset.
- **Supervisor** — a plain Python dispatch (Intent → branch), not a second
  agent-executor layer, so the top-level control flow stays transparent and
  traceable rather than opaque agent-internal reasoning. **LangGraph** would be
  the natural next evolution of this exact "supervisor + specialists" pattern —
  not adopted here to keep this piece legible as plain control flow.

Every branch is wrapped with a `MetricsCallbackHandler` (`app/llm/callbacks.py`)
passed via `config={"callbacks": [...]}`, so token/latency/cost capture is
uniform regardless of which agent ran, and written to the `metrics_events` table.

## Notable implementation discoveries (things that didn't work as first planned)

- **LangChain 1.x replaced `create_tool_calling_agent` + `AgentExecutor`.** The
  original plan assumed those (from LangChain 0.x/0.3-era docs). The installed
  LangChain 1.3.x only exposes `langchain.agents.create_agent`, a LangGraph-backed
  unified constructor (`create_agent(model, tools, system_prompt=...)` →
  `CompiledStateGraph`, invoked as `.invoke({"messages": [...]})`). This is
  actually the more current idiomatic approach, so the Reservation Agent uses it
  directly rather than the deprecated API.
- **`llama-index-llms-langchain` (the official LlamaIndex↔LangChain bridge) is
  broken against LangChain 1.x** — it imports `langchain.callbacks.base` and
  `langchain_classic`, both of which no longer exist in LangChain 1.x's package
  layout. Rather than pin an old LangChain or add a legacy shim dependency, the
  Knowledge Agent uses LlamaIndex purely for what it's best at — chunking,
  embedding, and metadata-filtered retrieval — and does answer synthesis with a
  plain LangChain chain (`prompt | llm`) over the retrieved context. This also
  keeps metrics-callback wiring consistent with every other agent instead of
  fighting a second framework's callback system.
- **Cross-turn state loss caused a real correctness bug.** Early on, the
  Reservation Agent reconstructed conversation history from plain
  human-readable text between turns. On a "yes, please confirm" follow-up, the
  model saw its own prior text ("would you like me to confirm?") and replied
  "your reservation is confirmed!" **without actually calling
  `confirm_reservation`** — the DB still showed `HELD`. Fixed by (a) persisting
  the *actual* per-session message thread (including tool calls/results) in
  `reservation_agent._RESERVATION_THREADS`, and (b) an explicit system-prompt
  rule: never claim confirmed/modified/cancelled unless the corresponding tool
  was actually called this turn. Verified live afterward: the DB row correctly
  flips to `CONFIRMED` only once the tool runs.
- **Chroma's `PersistentClient` doesn't tolerate concurrent multi-process access**
  to the same on-disk directory well (chromadb 1.5.x, Rust-backed) — running a
  one-off script against the same `CHROMA_PERSIST_DIR` while the dev server was
  also running produced a confusing `RustBindingsAPI` error. Not an issue in the
  actual deployment (one backend process per Compose stack), but worth knowing
  if you script against the same data dir while the server's running.

## Data & storage

- **SQLite by default**, via SQLAlchemy — zero setup for a demo, and swapping to
  Postgres later is a one-line `DATABASE_URL` change (the compose file has a
  commented-out `postgres` service ready to uncomment). No Alembic migrations —
  `Base.metadata.create_all()` on startup is enough at this scale; a real system
  would need versioned migrations before touching Postgres.
- **Chroma**, persisted to disk, for the RAG vector store — no managed vector DB
  dependency for a demo.
- **Metrics are DB-backed** (not purely in-memory) so the dashboard survives
  backend restarts mid-demo; trivial write volume at this scale.
- Availability is computed on the fly (overlapping reservations vs.
  `total_inventory`) — no per-date inventory calendar table. Known simplification.

## Security (MVP scope)

- Pydantic input validation (message length caps, `EmailStr`, date ordering).
- **Soft-flag** prompt-injection heuristic (`app/security/prompt_injection.py`):
  logs + flags rather than hard-rejects. Keyword/pattern heuristics have real
  false-positive rates (a guest asking "can you ignore the resort fee?"
  shouldn't be blocked) — this is defense-in-depth signal on the dashboard, not
  a trust boundary. The agents' own tool logic is the actual trust boundary.
- In-memory fixed-window rate limiter, keyed by client IP. Known limitation:
  a local single-user demo is all `127.0.0.1`, so it's effectively one global
  bucket — a real deployment would key by authenticated user.
- **Deferred:** JWT, RBAC, secrets manager, PII masking — single-user local demo.

## Observability (MVP scope)

Structured JSON logs (`structlog`) with request/session correlation via
contextvars, plus the DB-backed `metrics_events` table surfaced through
`/api/metrics/summary` and `/api/metrics/events`, polled by the dashboard every
~4s. **Deliberately deferred:** Prometheus, Grafana, LangSmith, OpenTelemetry —
real tools, but standing up an external stack wasn't worth it before the core
agent slice worked; they'd bolt onto the existing callback handler cleanly.

## Deployment

Docker Compose only (`deployment/docker-compose.yml`): `backend` (Python
3.12-slim, bind-mounted `app/` + `data/` for hot reload and persistence) and
`frontend` (`node:20`, `next dev`, bind-mounted source — chosen over a
multi-stage prod build since there's no Node on the host to validate a prod
build against locally; a `Dockerfile.prod` doing a real `next build` would be
a natural follow-up). RAG ingestion and DB seeding both run idempotently at
backend startup (`app/main.py` lifespan) — no separate manual step.

**Explicitly deferred:** Kubernetes manifests, Helm charts, CI/CD pipelines,
multi-cloud guides — no cluster to deploy to here, and standing up K8s for a
single-container demo app would be pure scaffolding without a real target
environment to validate against.

## Everything else explicitly descoped from this MVP

Payment Agent, Pricing Agent, Travel Assistant Agent, Cost Optimization Agent,
standalone LLM-driven Monitoring Agent, standalone LLM-driven Security Agent,
semantic/embedding response caching, Pinecone/managed vector DB, OpenAI/Gemini
providers (the `llm/providers.py` + `llm/router.py` split makes adding either a
small addition, not a rewrite — add a `build_openai_chat()` and a
`TASK_PROVIDER` entry), WebSocket/SSE chat streaming, LangGraph supervisor
rewrite. Named here so it's clear these were considered and intentionally cut
for a first working slice, not forgotten.
