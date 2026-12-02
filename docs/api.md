# API

FastAPI publishes OpenAPI at `/openapi.json` and interactive docs at `/docs`. All endpoints are versioned under `/v1` except health checks.

- `POST /v1/auth/register`, `/login`, `/logout`; `GET /v1/auth/me`.
- `GET/POST /v1/projects`; `POST /v1/projects/{id}/demo` opt-in synthetic fixtures.
- `GET/POST /v1/organizations`; `POST /v1/projects/{id}/organization` assigns a project. `GET/POST /v1/projects/{id}/members` lists/grants project roles (owner writes only).
- `GET/POST /v1/api-keys`; `DELETE /v1/api-keys/{id}` revokes immediately.
- `POST /v1/ingest` accepts `Authorization: Bearer ctx_...` and `{traces:[...]}`. The key determines project scope. API keys cannot read traces.
- `POST /v1/otlp/v1/traces` accepts OTLP/HTTP JSON with the same ingestion key. Protobuf is unsupported.
- `GET /v1/traces?project_id=...&q=...&status=...&environment=...&limit=30&offset=0` returns `items,total`.
- `GET /v1/traces/{id}`, `/v1/spans/{id}`, `/v1/agents`, `/v1/sessions`.
- `GET /v1/analytics/{overview|cost|latency|errors}?project_id=...&days=7&environment=...` returns a shared aggregate schema.
- `POST /v1/traces/compare` with `left,right` trace IDs.
- `POST /v1/traces/{id}/diagnose`; `/replay` with `mode:recorded`, or `mode:live,adapter:local-research|local-rag|local-support,input:...` for allowlisted deterministic local execution.
- `GET/POST /v1/evaluations`; POST accepts `trace_id,reference`.
- `GET/POST /v1/datasets`; POST accepts `project_id,name,items`.
- `GET/POST /v1/datasets/{id}/versions`; `POST /v1/datasets/{id}/evaluate` schedules a background batch; `GET /v1/evaluation-runs` lists stored runs.
- `GET/POST /v1/alerts`; POST accepts `project_id,name,metric,threshold,window_days,cooldown_minutes`.
- `POST /v1/alerts/{id}/check`, `GET /v1/alert-events`, `POST /v1/alert-events/{id}/acknowledge`.
- `GET /v1/events/stream?project_id=...` emits SSE refresh events.
- `GET /health`, `/ready` (database connectivity check).

Session endpoints require an HttpOnly cookie. Errors use FastAPI's `detail` field, including structured validation errors. Boundary middleware returns plain text for origin, size and rate-limit failures. Pagination is bounded to 100 traces. Ingestion is bounded to 2 MB, 100 traces and 1,000 spans per trace. Unknown trace/span collisions return 409; cycles return 422. Out-of-order unresolved parent IDs remain inspectable as orphans until their parent arrives.

Trace queries additionally support `sort=started|agent|status`, `direction=asc|desc`, exact `agent`, `model` and optional `days`. Analytics excludes recorded reconstructions unless their environment is explicitly selected.

Production additions: GET /v1/jobs exposes safe queue status; GET /v1/replay-adapters lists configured names/effect declarations; POST /v1/alert-events/{id}/resolve resolves alerts. Alert rules also accept direction, severity and an operator-allowlisted webhook_url. External live replay requires request_id, with explicit authorize_side_effects for owner/admin execution when declared. See production.md and replay-adapters.md.
