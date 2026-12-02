# Deployment

Copy `.env.example` to `.env`, set a new database password and run `docker compose up --build`. PostgreSQL is health-gated; the API applies Alembic migrations before Uvicorn starts; web waits for API readiness. Ports bind to loopback. No Redis service is needed in the initial synchronous pipeline.

Containers run as non-root users. The React application builds to static assets with Vite; server.mjs serves them and streams /api requests to FastAPI. Put an HTTPS reverse proxy in front of the web container, set COOKIE_SECURE=true and CORS_ORIGINS to the exact public origin, and keep database/API ingress private. Back up the PostgreSQL volume and test restoration. Configure logging collection and monitor `/ready`; the readiness check currently verifies database connectivity, not migration drift.

Native production: run `npm run build` in `frontend`, then `npm start`. The lightweight Node server serves `dist/`, falls back to index.html for React Router routes and streams `/api` requests (including SSE) to FastAPI. Set API_INTERNAL_URL at server startup; its default is http://127.0.0.1:8000. Native development uses `npm run dev` with the Vite proxy. Set DATABASE_URL before migrations and API startup. Set AUTO_CREATE_SCHEMA=false in managed deployments.

MODEL_PRICING_JSON accepts an array of immutable rate entries: `model,effective_from,input,output,cached`. Rates are USD per million tokens and effective_from must include a timezone. Example rates in tests are fictional, not provider prices. Costs are fixed at ingestion and are not retroactively recomputed. Validate configuration in staging before accepting telemetry.

Rates may include an optional provider discriminator. Negative rates and timezone-naive effective dates are rejected at startup. RATE_LIMIT_PER_MINUTE defaults to 300 per process/key or IP; increase it only for controlled load tests and replace the process-local store before horizontal scaling.

This host lacks Docker. Dockerfiles and Compose configuration are supplied but container startup is not claimed verified. Nothing has been deployed to cloud infrastructure or published as a package.
