# Implementation report — 2 December 2026

Cortex now has a functional, tested local observability workflow. This is a substantial core implementation, **not completion of every feature in the original production roadmap**. No deployment, hosted Git repository or package publication has been performed.

## Implemented product

- Account registration, login/logout, expiring cookie sessions, organizations, project switching and owner-managed admin/developer/viewer project roles.
- Project-scoped, hashed, ingestion-only API keys with one-time secret display, creation and revocation. Rotation uses replacement followed by revocation.
- Authenticated transactional batch ingestion with validation, recursive redaction, size/rate limits, idempotency, cycle detection, out-of-order spans, batch isolation and UTC normalization.
- Python SDK: sync/async decorators, context managers, contextvars, nested spans, exception capture, sampling, bounded background batching/retries, flush/shutdown and capture controls. Secondary TypeScript batch exporter.
- Explicit non-streaming OpenAI and LangGraph invocation adapters, plus an OTLP/HTTP JSON receiver. Provider integrations have contract tests, not live-account certification.
- React dark/light dashboard, responsive navigation, project/environment/time controls, command palette, telemetry charts and latency/model/cost summaries.
- Paginated/searchable trace explorer, column visibility, tree/waterfall, interactive graph, payload/error inspector, JSON export and deep links.
- Evidence-linked deterministic debugger, structural trace diff, reference-overlap evaluation, dataset versions and in-process background evaluation batches.
- Recorded replay with remapped IDs, original references and default analytics exclusion. Fresh live replay is limited to three deterministic local adapters; no external effects are performed.
- Manual alert threshold checks, cooldowns, stored events and acknowledgment API. Retention dry-run/apply utility.
- Dockerfiles, Compose with PostgreSQL, Alembic migrations, health/readiness checks, CI configuration, deterministic agents, documentation, load-test script and actual application screenshots.

## Repository and architecture

`frontend`: React/Vite application, Radix/shadcn-style components, TanStack Query/Table, Recharts and React Flow. `backend/app`: FastAPI routes, SQLAlchemy models, schemas, security, pricing, diagnostics, replay, evaluation and OTLP modules. `packages`: Python and TypeScript SDKs. `examples`: deterministic agents. `scripts`: checks, benchmarks and maintenance. `docs`: architecture, database, API, SDK, security, deployment, evaluation and contribution guides.

The initial architecture is a modular monolith. PostgreSQL is the container database; SQLite supports native development/tests. API keys derive tenant scope on the server. Analysis operates on stored telemetry. Redis, ClickHouse and object storage are deliberately absent until measurements justify them. Dataset/evaluation/replay/alert/audit persistence uses project-scoped JSON records; the full normalized schema is not implemented.

## Setup

Copy `.env.example` to `.env`, replace POSTGRES_PASSWORD, then run `docker compose up --build`. Open http://localhost:3000 and create an account/project/key. API docs are at http://localhost:8000/docs.

Native startup commands and SDK examples are in [README](../README.md). Run `python scripts/verify.py` for static/unit/build checks. With a production web build and Playwright Chromium installed, `python scripts/verify_runtime.py` owns temporary local servers, runs browser workflows and benchmarks, and stops them afterward.

## Executed verification

- **21 backend/SDK tests passed**, covering authentication, project/organization isolation, role restrictions, keys, ingestion/deduplication, out-of-order and cross-trace relationships, cycles, atomic rollback, timezone normalization, async SDK context, exporter failure, redaction, pricing, analytics, diagnostics, comparison, evaluations/versions/batches, alerts, OTLP and replay restrictions.
- **3 Vitest tests passed**; Ruff, ESLint and the frontend production build passed. Strict TypeScript was checked before the later user-requested migration to JavaScript.
- **Playwright: 1 end-to-end scenario passed**, exercising account creation, project/key creation, real HTTP ingestion, explorer/span inspection, debugger, recorded replay, comparison, demo loading, theme/mobile screenshots, logout and login.
- The initial Next.js implementation had zero known production npm advisories after updating Next.js to 16.4.6 and Zod to 4.6.7. Next.js has since been removed in the user-requested React/Vite migration; see PROGRESS.md for the latest audit and verification. Python dependency auditing was not executed.
- Alembic migration commands and native HTTP readiness checks executed successfully. Docker/Compose and PostgreSQL runtime integration were **not executed** because Docker is unavailable on the host. CI configuration is supplied but has not run on GitHub.
- Final verification host: Windows 11 build 26200, Python 3.12.6, final elevated Node profile 26.13.1. Earlier checks also used Node 24.11.0. Containers target Node 24 and Python 3.12. Coverage is unmeasured because the coverage module is unavailable.

## Measured benchmark

Sequential loopback HTTP ingestion into SQLite, 20 batches × 50 spans, 1,000 spans total, 12 logical CPUs: before relationship preloading **450.98 spans/s** (request P95 125.42 ms); afterward **897.18 spans/s** (1.115 s total, request P50 59.14 ms, P95 66.42 ms). These are two small local runs, not a controlled production comparison or a million-span result. The 1,000 spans/s target remains unmet. Other performance/coverage targets are unmeasured. See [benchmarks](benchmarks.md).

## Remaining scope and production limitations

- Full normalized domain schema, organization membership/invitation lifecycle, password reset, signup restrictions and PostgreSQL row-level security.
- Concurrency hardening for duplicate ingestion, late parents and dataset version numbers across multiple API processes; distributed/bounded rate limiting and durable background job retries.
- SQL-based high-volume analytics, retention of auxiliary records, large-payload storage and comprehensive audit/event administration.
- Automatic provider node/stream instrumentation, Anthropic adapter and OTLP protobuf/metrics/logs/events/links.
- Additional evaluation criteria, custom/LLM judges, durable queues, evaluation score diffing and richer batch/version UI.
- Authorized external live replay adapters, modified model/prompt execution and side-effect authorization workflows. Arbitrary replay remains deliberately unsupported.
- Scheduled alerts, webhook/Slack/email delivery, SSRF-tested webhook policy, evaluation/tool-failure alert criteria and full alert resolution UI.
- Playground, advanced trace/tag/date/column sorting controls, full agent/session detail pages and long-lived in-progress telemetry streaming. The API supports additional filters/sorting beyond the current UI.
- Million-span PostgreSQL load tests, measured SDK/analytics latency, coverage target, complete browser accessibility audit and verified container deployment.

Before external use: verify Compose/PostgreSQL, terminate HTTPS, enable secure cookies, configure an exact origin allowlist and historical model prices, establish backup/retention policy, audit dependencies, lock down signup and validate concurrency/load behavior. Do not interpret heuristic evaluations or diagnostic observations as verified facts.
