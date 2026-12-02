# Deployment

For local development, copy .env.example to .env, set a database password and run docker compose up --build. For production use [production.md](production.md) and docker-compose.production.yml: private PostgreSQL/API/web services, a durable worker and Caddy HTTPS on public ports 80/443. Migrations run before API startup and are serialized with a PostgreSQL lock. No Redis service is required for the durable SQL queue.

API/web containers run as non-root users. Vite builds the React assets; server.mjs serves them and streams API requests. Production refuses insecure configuration, and /ready verifies database access and migration head. Worker health checks detect a stale heartbeat. Structured API request logs avoid request payloads and credentials. Run backup restore drills and monitor disk, TLS renewal and worker health.

Native production: run `npm run build` in `frontend`, then `npm start`. The lightweight Node server serves `dist/`, falls back to index.html for React Router routes and streams `/api` requests (including SSE) to FastAPI. Set API_INTERNAL_URL at server startup; its default is http://127.0.0.1:8000. Native development uses `npm run dev` with the Vite proxy. Set DATABASE_URL before migrations and API startup. Set AUTO_CREATE_SCHEMA=false in managed deployments.

MODEL_PRICING_JSON accepts an array of immutable rate entries: `model,effective_from,input,output,cached`. Rates are USD per million tokens and effective_from must include a timezone. Example rates in tests are fictional, not provider prices. Costs are fixed at ingestion and are not retroactively recomputed. Validate configuration in staging before accepting telemetry.

Rates may include an optional provider discriminator. Negative rates and timezone-naive effective dates are rejected at startup. Production RATE_LIMIT_PER_MINUTE defaults to 300 for a client/token identity, with separate IP-wide and authentication budgets backed by atomic database counters. Increase limits only after load testing.

The development host lacks Docker, so the production stack is verified in hosted Linux CI, including HTTPS, PostgreSQL, restart recovery, browser workflows and backup restore. No public host/domain has been deployed automatically; actual DNS, public certificate issuance, off-host backups and capacity must be configured on your chosen host.
