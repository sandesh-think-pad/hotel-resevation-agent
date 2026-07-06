# Hotel Reservation Multi-Agent Platform

A portfolio/demo multi-agent AI hotel reservation assistant: LangChain-orchestrated
specialist agents (intent classification, search, reservations, RAG-backed policy
Q&A) behind a FastAPI backend, with a Next.js chat UI and a live agent-monitoring
/ cost-analytics dashboard.

This is an intentionally scoped **MVP slice** of a much larger enterprise spec —
see [`docs/architecture.md`](docs/architecture.md) for what's built, the design
decisions behind it, and what's deliberately deferred.

## Architecture at a glance

```
Guest message
   -> Supervisor (orchestration/supervisor.py)
        -> Intent Agent          (Ollama/llama3.1 — free, local classification)
        -> Hotel Search Agent    (Claude — NL param extraction + deterministic SQL search)
        -> Reservation Agent     (Claude — real tool-calling agent: hold/confirm/modify/cancel)
        -> Knowledge Agent       (Claude — LlamaIndex + Chroma RAG over hotel policies/FAQs)
        -> chit-chat fallback    (Ollama)
```

Every LLM call is wrapped with a metrics callback that records tokens, latency,
provider, and estimated cost to a `metrics_events` table — that's what powers the
dashboard's cost/latency/success charts in real time.

## Prerequisites

- Docker (with Docker Compose)
- An [Anthropic API key](https://console.anthropic.com/) (used for search
  extraction, the reservation agent, and RAG answer synthesis)
- [Ollama](https://ollama.com/) running locally with a model pulled, e.g.:
  ```
  ollama pull llama3.1
  ```
  (used for free, local intent classification and chit-chat)

## Running it

```bash
cp .env.example .env
# edit .env and set ANTHROPIC_API_KEY

docker compose -f deployment/docker-compose.yml --env-file .env up --build
```

- Chat UI: http://localhost:3000/chat
- Monitoring dashboard: http://localhost:3000/dashboard
- API docs (Swagger): http://localhost:8000/docs

On first startup the backend seeds a small set of mock hotels/rooms into SQLite
and ingests the policy/FAQ markdown docs into a local Chroma vector store — both
steps are idempotent, so subsequent restarts are fast no-ops.

**macOS/Windows Docker Desktop note:** the backend reaches your host's Ollama via
`http://host.docker.internal:11434`, which is already wired up in the compose
file. On Linux, either run Ollama in a container on the same network, or point
`OLLAMA_BASE_URL` in `.env` at your host's real IP.

## Try it

In the chat UI:
- *"Find me a hotel in Austin for 2 guests under $250"* — routes to the Search Agent
- *"What's your cancellation policy?"* — routes to the Knowledge Agent (RAG)
- *"Book the Standard King at Grand Plaza for Sept 5-7, I'm Jane Doe, jane@example.com"*
  — routes to the Reservation Agent, which holds the room and asks you to confirm
- Ask a policy question *mid-booking* ("does it allow pets?") — the Reservation
  Agent calls the same Knowledge Agent tool without leaving the flow

Watch the dashboard update live as you chat — note Ollama-routed calls (intent
classification, chit-chat) show `$0` cost.

## Running the backend without Docker

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example .env   # edit with your keys; DATABASE_URL/CHROMA_PERSIST_DIR
                          # can point at ./data instead of /app/data locally
uvicorn app.main:app --reload
```

The frontend requires Node.js — if you don't have it locally, run it via Docker
Compose (`docker compose ... up frontend`) even while iterating on the backend
natively.

## Tests

```bash
cd backend
source .venv/bin/activate
pytest -v
```

Covers each agent's core logic (mocked LLM calls for determinism — no API cost),
the reservation lifecycle, RAG metadata filtering, security middleware, and one
full integration test through the FastAPI app (`test_integration_chat_flow.py`).

## Project layout

```
backend/app/
  agents/          Intent, Search, Reservation, Knowledge agent modules
  orchestration/    Supervisor (routing) + session history
  rag/              LlamaIndex ingestion + retrieval, policy/FAQ documents
  llm/              Multi-provider router (Claude/Ollama), metrics callback
  security/         Prompt-injection heuristic, rate limiter
  monitoring/        Structured logging
  db/               SQLAlchemy models, seed data, CRUD
  api/              FastAPI routes (chat, hotels, reservations, metrics, health)
backend/tests/      pytest suite
frontend/app/       Next.js App Router: /chat, /dashboard
deployment/         docker-compose.yml
docs/               architecture.md — decisions log & deferred scope
```

## What's deferred

This MVP intentionally does not include: Payment/Pricing/Travel/Cost-Optimization
agents, standalone LLM-driven Monitoring/Security agents, semantic response
caching, a managed vector DB (Pinecone), Kubernetes/Helm/CI-CD, Prometheus/
Grafana/LangSmith/OpenTelemetry, JWT/RBAC/secrets management/PII masking,
multi-cloud deployment guides, OpenAI/Gemini providers, DB migrations, and
WebSocket/SSE chat streaming. See [`docs/architecture.md`](docs/architecture.md)
for the reasoning and how each would slot in.
