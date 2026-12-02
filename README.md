# Cortex

**Complete visibility into every AI agent execution.**

Cortex is a self-hosted agent observability application built with React, Vite, FastAPI and PostgreSQL. It connects account creation, project keys, Python instrumentation, persistent traces and an inspection dashboard, with durable jobs and a tested HTTPS deployment stack. Supported capabilities and capacity limits are documented; this is not a claim that every advanced roadmap feature is complete.

## Run locally

Prerequisites: Docker with Compose, or Python 3.12 and Node 24 for native development.

```bash
cp .env.example .env
# Set POSTGRES_PASSWORD in .env to a fresh random password.
docker compose up --build
```

Open **http://localhost:3000** and create an account. Create a project, create an API key under API Keys, and save the secret immediately. API reference: http://localhost:8000/docs.

For native development (SQLite fallback):

```bash
python -m pip install -r backend/requirements-dev.txt -e packages/python-sdk
cd backend
python -m alembic upgrade head
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal:

```bash
cd frontend
npm ci
npm run dev
```

Windows PowerShell may require `npm.cmd` instead of `npm`. Set `DATABASE_URL` before migration and API startup to use PostgreSQL. Never use SQLite performance measurements as PostgreSQL results.

Run `python -m app.worker` from `backend` in another terminal for queued evaluations, scheduled alerts and retention. Docker Compose starts the worker automatically.

## Production deployment

Follow [the production guide](docs/production.md). Set POSTGRES_PASSWORD and CORTEX_DOMAIN in a private `.env`, point the domain to your host, then run:

```bash
docker compose -f docker-compose.production.yml up --build -d --wait
docker compose -f docker-compose.production.yml exec api python -m app.manage create-user --email you@example.com
```

Caddy handles HTTPS; only ports 80/443 are public. Production startup requires PostgreSQL, secure cookies and exact HTTPS origins. Public registration defaults off. The account command prompts for its password. Use `https://YOUR_DOMAIN/api` as the SDK endpoint. Backups, restore drills, operator-configured webhooks and replay adapters are covered in the guide.

## Instrument an agent

```python
from cortex import Cortex
import os

cortex = Cortex(api_key=os.environ['CORTEX_API_KEY'])

@cortex.trace(name='research-agent')
def research(query):
    with cortex.context('knowledge.search', 'retriever', input=query) as span:
        span['output'] = ['A local document']
    return 'A local answer'

research('Explain distributed systems')
cortex.flush()
cortex.close()
```

The server infers the project from the API key. The SDK's `project` argument is descriptive only; it never grants access. `capture=False` disables automatic argument and result capture. Supply application-visible metadata only, never hidden model reasoning.

Run deterministic examples without paid model accounts:

```bash
export CORTEX_API_KEY=YOUR_KEY
python examples/agents.py --agent research
python examples/agents.py --agent rag
python examples/agents.py --agent support --query 'fail refund lookup'
```

PowerShell: `$env:CORTEX_API_KEY='YOUR_KEY'`. The support failure is intentional and propagates to the caller while telemetry records the exception. **Load demo** creates 48 explicitly synthetic traces in environment `demo`, including failures and overlapping spans. It is opt-in and rejects a second seed in the same project.

## Implemented

- Registration, login/logout, expiring HttpOnly sessions, scrypt password hashes, organizations, owner-managed project roles and hashed ingestion API keys.
- Transactional batch ingestion, replayed-batch deduplication, recursive redaction, bounded storage, PostgreSQL shared rate limiting, cycle checks and serialized out-of-order relationships.
- Server-paginated trace explorer, status/environment/search filters, column visibility, export and deep links.
- Nested execution tree and waterfall, interactive React Flow graph, span input/output/error/metadata inspection.
- Stored-telemetry dashboards, token counts, nearest-rank latency percentiles, explicit unpriced states and decimal historical pricing.
- Polling-backed SSE with reconnect and independent polling fallback.
- Evidence-linked deterministic diagnostics, structural trace comparison, heuristic reference evaluations, versioned datasets with durable leased jobs, recorded/local replay and configured HTTPS agent replay with side-effect authorization and idempotency guards.
- Scheduled threshold alert checks, cooldowns, history, acknowledgment/resolution, signed SSRF-resistant webhooks and retry status.
- Installable Python SDK with sync/async decorators, contextvars, sampling, bounded background export, retries, flush and redaction. Explicit OpenAI/LangGraph invocation adapters, OTLP/HTTP JSON receiver and secondary TypeScript batch exporter.
- Dark/light interface, responsive navigation, command palette, loading, error and empty states.

## Architecture

```mermaid
flowchart LR
    Agent[Python agent] --> SDK[Bounded SDK exporter]
    SDK --> API[FastAPI modular monolith]
    Browser[React dashboard] --> Proxy[Same-origin API proxy]
    Proxy --> API
    API --> DB[(PostgreSQL)]
    DB --> Analytics[Analytics and deterministic diagnostics]
    Analytics --> API
```

`backend` owns authentication, authorization, ingestion and analysis. `frontend/src` contains React Router pages, JSX components, JavaScript API helpers and CSS styles. Vite serves development builds; server.mjs serves production assets with an API proxy. A separate worker consumes durable PostgreSQL jobs, checks alerts and applies retention. `packages` holds SDKs; `scripts` holds verification and backups; `infrastructure` holds HTTPS/backup scheduling. Redis is unnecessary for the initial leased SQL queue.

## Verification

```bash
python -m pytest backend/tests -q
python -m ruff check --config pyproject.toml backend packages/python-sdk
cd frontend
npm run lint
npm test
npm run build
# With API and web running and Playwright Chromium installed:
npm run test:e2e
```

See [PROGRESS.md](PROGRESS.md) for executed results, [benchmarks](docs/benchmarks.md) for measured results and targets, and [the implementation report](docs/implementation-report.md) for verification limits. No cloud deployment or package publication has been performed.

## Documentation

[Architecture](docs/architecture.md) · [Database](docs/database.md) · [API](docs/api.md) · [SDK](docs/sdk.md) · [Security](docs/security.md) · [Deployment](docs/deployment.md) · [Evaluations](docs/evaluations.md) · [Benchmarks](docs/benchmarks.md) · [Contributing](docs/contributing.md)

## Known limitations and next work

Remaining product work includes full organization invitation/membership administration, fully normalized evaluation entities, automatic provider node instrumentation, OTLP protobuf support, LLM judges and a million-span capacity benchmark. The current implementation uses project-scoped JSON records for datasets, evaluations, alerts, replays and audits. External adapters and webhook destinations must be explicitly configured and tested by the operator. See the production guide and implementation report for exact scope and verification.

## Actual application

![Cortex dashboard with explicitly seeded synthetic telemetry](docs/screenshots/overview.png)

Before public operation: terminate HTTPS, enable secure cookies, set an exact CORS allowlist, restrict signups as needed, apply migrations, configure and validate pricing, set backups and retention, and load-test PostgreSQL. Costs are estimates derived from configured prices, not provider invoices.

Contributions are welcome under [Apache-2.0](LICENSE). No customer claims or adoption statistics are included.
