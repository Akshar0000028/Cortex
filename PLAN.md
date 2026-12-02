# Cortex implementation roadmap

Build a modular monolith with React/Vite, FastAPI, SQLAlchemy and PostgreSQL. SQLite supports local tests only. Capture application-visible telemetry, never private reasoning.

1. Foundation: repository, schema, authentication, project authorization, containers.
2. Observability: authenticated idempotent ingestion, Python SDK, deterministic agents, trace explorer and inspector.
3. Analytics: persisted telemetry aggregation, pricing with explicit unknown values, live events.
4. Intelligence: deterministic evaluations, evidence-linked diagnostics, structural trace diff, recorded replay.
5. Hardening: isolation/security tests, CI, retention, alerts and deployment checks.
6. Launch: landing page, onboarding, documentation and honest verification report.

Each milestone records actual verification and remaining limitations in PROGRESS.md. Advanced services and paid integrations follow a verified core.

## Production hardening follow-up

1. Diagnose and fix hosted browser CI; add PostgreSQL and container integration gates.
2. Enforce production configuration, secure browser/proxy boundaries, shared throttling and bounded requests.
3. Make evaluation jobs durable, retryable and transaction-safe; serialize conflicting ingestion and dataset updates.
4. Add scheduled alerts and SSRF-resistant configured webhooks, retention and tested backup/restore commands.
5. Supply HTTPS reverse-proxy deployment with explicit domain configuration and durable volumes.
6. Run local checks, push changes and verify the hosted pipeline, including Docker/PostgreSQL. Report exact residual limits rather than treating a passing build as a production certification.
