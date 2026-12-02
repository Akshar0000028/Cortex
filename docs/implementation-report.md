# Cortex implementation and production-readiness report

The supported self-hosted deployment is React/JavaScript/Vite, FastAPI, PostgreSQL, a durable worker and Caddy HTTPS. The code is published at https://github.com/Akshar0000028/Cortex. No public application host or paid infrastructure has been deployed automatically.

## Implemented

- Accounts, expiring secure sessions, organizations, project roles, scoped hashed ingestion keys, account bootstrap/reset and session revocation.
- Transactional/idempotent ingestion, redaction, timezone validation, bounded payloads/storage, out-of-order relationships and PostgreSQL concurrency locks.
- Python sync/async SDK, explicit OpenAI/LangGraph adapters, OTLP/HTTP JSON and a secondary TypeScript exporter.
- React dashboard, SQL analytics, tree/waterfall/graph, span inspector, exports, deep links, themes, command palette and polling-backed SSE.
- Evidence-linked diagnostics, structural diff, deterministic reference evaluations, versioned datasets and durable leased/retryable jobs.
- Recorded replay, deterministic local live replay and operator-configured HTTPS agent adapters with side-effect authorization, request fingerprinting/idempotency and unknown-outcome protection.
- Scheduled alerts, six metrics, cooldown/severity, signed allowlisted webhooks, retry/job history, acknowledgment/resolution and automatic retention.
- Production-only configuration guards, shared PostgreSQL request/auth/IP limits, private service networking, proxy header control, CSP, secure cookies and HTTPS termination.
- Container migrations, health checks, worker heartbeat, restart recovery, backup checksums, scratch-database restore verification and daily backup timer templates.

## Verification

Local backend: 43 tests passed, three PostgreSQL-only tests skipped locally, 86% statement coverage. Local frontend: ESLint, three Vitest tests and Vite production build passed. Full npm and Python runtime dependency audits reported no known vulnerabilities at verification time.

Hosted CI is pinned to Ubuntu 24.04 after diagnosing Playwright incompatibility with the newer ubuntu-latest image. The production pipeline passed for e3b3d22: PostgreSQL concurrency tests, HTTPS container startup, secure cookies, real SDK ingestion, SQL analytics, evaluation recovery after API/worker restart, Playwright workflows, pg_dump backup and pg_restore into a scratch database. Release changes additionally test configured replay contracts and expand the browser scenario to evaluate and execute local replay. See the latest [CI run](https://github.com/Akshar0000028/Cortex/actions) for the exact release SHA/status.

The development host has no Docker; Docker/PostgreSQL verification is performed on the hosted Linux runner. The supported images target Python 3.12 and Node 24. Real DNS/public certificate issuance is host-specific; CI uses explicitly permitted localhost certificates, while real clients must verify TLS.

## Run and deploy

Local commands are in README.md. Production instructions are in docs/production.md. Set POSTGRES_PASSWORD and CORTEX_DOMAIN in a private .env; start docker-compose.production.yml; bootstrap an account interactively. Use https://YOUR_DOMAIN/api as the SDK endpoint. Keep public registration disabled unless intentionally enabled.

Configure model pricing, retention, backup transfer, monitoring, webhook hosts/signing secrets and any external replay endpoints. Webhook receivers must deduplicate event IDs. External agent adapters must honor the documented idempotency protocol and be tested by the operator before enabling side effects.

## Scope and limits

This is readiness for the documented self-hosted core, not a security certification or an unlimited-scale SLA. Remaining product scope includes full organization invitation administration, normalized evaluation entities, LLM judges, automatic provider node/stream instrumentation, OTLP protobuf, richer evaluation comparison and a million-span capacity test.

Generic project-scoped JSON records remain for evaluations/datasets/alerts/audits. Latency percentiles load one duration per selected trace; repeated identical sibling spans can align ambiguously in diff. The SDK exports completed roots and does not track detached tasks after their root returns. Secret redaction is a baseline, not complete DLP. Payload/disk encryption and encrypted off-host backups are operator responsibilities.

Earlier local benchmarks measured 897 spans/s across 1,000 SQLite spans before production hardening. They are not current PostgreSQL throughput claims. Capacity and rate limits must be measured on the deployment host; no million-span or 1,000 spans/s production target is claimed achieved.
