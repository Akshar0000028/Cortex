# Cortex

**Complete visibility into every AI agent execution.**

Cortex is a self-hosted agent observability application built with React, Vite, FastAPI and SQLAlchemy. The implemented vertical slice connects account creation, project keys, Python instrumentation, persistent traces and a functional inspection dashboard. This repository is an initial engineering implementation, not a claim that every launch requirement is complete.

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
python -m pip install -r backend/requirements.txt -e packages/python-sdk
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
- Transactional batch ingestion, replayed-batch deduplication, recursive redaction, request limits, process-local rate limiting, cycle checks and out-of-order parent handling.
- Server-paginated trace explorer, status/environment/search filters, column visibility, export and deep links.
- Nested execution tree and waterfall, interactive React Flow graph, span input/output/error/metadata inspection.
- Stored-telemetry dashboards, token counts, nearest-rank latency percentiles, explicit unpriced states and decimal historical pricing.
- Polling-backed SSE with reconnect and independent polling fallback.
- Evidence-linked deterministic diagnostics, structural trace comparison, heuristic reference evaluations, versioned datasets with background batches, recorded replay and allowlisted local live replay.
- Manual threshold alert checks, cooldowns, persisted alert events and acknowledgment API.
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

`backend` owns authentication, authorization, ingestion and analysis. `frontend/src` contains React Router pages, JSX components, JavaScript API helpers and CSS styles. Vite serves development builds; server.mjs serves production assets with an API proxy. `packages/python-sdk` and `packages/typescript-sdk` hold instrumentation clients. `examples`, `scripts`, `docs`, and `.github/workflows` hold demos, maintenance/benchmarks, documentation and CI. Redis is deliberately absent: the core works synchronously before introducing distributed queues.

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

This is a working core, not a production certification. Remaining work includes full organization membership administration, production-scale SQL analytics, distributed rate limits, fully normalized evaluation entities, durable background jobs, automatic provider node instrumentation, OTLP protobuf support, externally configured side-effect-authorized replay adapters, LLM judges, webhook delivery and a million-span benchmark. The current implementation uses generic project-scoped records for datasets, evaluation results, alerts, replay runs and audits. It does not implement all normalized entities from the requested roadmap. See the implementation report for the current exact scope.

## Actual application

![Cortex dashboard with explicitly seeded synthetic telemetry](docs/screenshots/overview.png)

Before public operation: terminate HTTPS, enable secure cookies, set an exact CORS allowlist, restrict signups as needed, apply migrations, configure and validate pricing, set backups and retention, and load-test PostgreSQL. Costs are estimates derived from configured prices, not provider invoices.

Contributions are welcome under [Apache-2.0](LICENSE). No customer claims or adoption statistics are included.
