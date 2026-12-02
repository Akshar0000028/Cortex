# Production deployment and recovery

The supported deployment is a single host running PostgreSQL, API, durable worker, React static server and Caddy HTTPS reverse proxy. Only ports 80/443 are public. API/database/web internal ports are not published. Browser sessions use secure HttpOnly cookies; public signup is disabled by default.

## Configure and launch

Prerequisites: Linux, Docker Compose v2, a domain pointing to the host, ports 80/443 open and a fresh strong database password. Keep `.env` private; never commit it.

```bash
cp .env.example .env
# Set POSTGRES_PASSWORD and CORTEX_DOMAIN in .env.
chmod 600 .env
docker compose -f docker-compose.production.yml config --quiet
docker compose -f docker-compose.production.yml up --build -d --wait
docker compose -f docker-compose.production.yml exec api python -m app.manage create-user --email you@example.com
```

The account command prompts for the password without putting it in arguments or logs. Open `https://YOUR_DOMAIN/workspace`. Caddy requests and renews the certificate when DNS and public connectivity are correct. For additional users, repeat create-user, or explicitly enable ALLOW_SIGNUPS after deciding your registration policy. Reset passwords with the same command using reset-password; existing sessions are revoked.

The Python SDK endpoint is **`https://YOUR_DOMAIN/api`**. Its exporter adds `/v1/ingest`. API keys remain server-side in your instrumented application, never in the React bundle.

## Required settings and boundaries

APP_ENV=production rejects SQLite, insecure cookies, wildcard/non-HTTPS origins and automatic schema creation. The production Compose file supplies those guards and a separate worker. Rate limits are atomic PostgreSQL counters; authentication also has an IP-based budget. The proxy overwrites client-IP headers, and the private Docker network prevents direct bypass of the trusted proxy.

Set historical MODEL_PRICING_JSON entries explicitly; unknown models remain unpriced. RETENTION_DAYS defaults to 30. The worker checks alerts periodically, removes expired sessions/counters and applies bounded trace retention. Monitor worker health; queued jobs remain durable if it stops. API readiness checks database connectivity and the migration head.

Evaluation jobs use transactionally persisted input snapshots, leases, retries and atomic result commits. A crashed worker is recoverable after the five-minute lease. Webhooks use at-least-once delivery: recipients must deduplicate X-Cortex-Event-ID. No exactly-once external delivery is claimed.

## Alerts and outbound delivery

Configure WEBHOOK_ALLOWED_HOSTS with exact public HTTPS hostnames and WEBHOOK_SIGNING_SECRET with at least 32 random characters. Create a rule using the API with webhook_url, severity, direction and metric. URLs are not returned in project list responses. Destinations are checked again on delivery, DNS is pinned for the connection, private/metadata addresses and redirects are rejected, and TLS certificates are verified.

Validate the signature as HMAC-SHA256 over the exact request body using the shared secret; the header is X-Cortex-Signature: sha256=.... Supported metrics: error_rate, p95, tokens, known_cost, evaluation_score and tool_failure_rate. Use direction=below for score degradation. Failed deliveries retry with backoff and appear as failed after five attempts. View jobs and alert history in the UI/API.

## Backups and restore drills

```bash
python3 scripts/database_backup.py backup --output backups/cortex-2026-12-02.dump
python3 scripts/database_backup.py verify --input backups/cortex-2026-12-02.dump
```

The first command uses pg_dump custom format and writes a SHA-256 checksum. The second verifies the checksum, restores to a randomly named temporary database, checks core tables and removes only that scratch database. It does not overwrite the primary database. Store backups encrypted off-host and restrict access: they contain sensitive application data. A backup on the same disk does not protect against host loss.

Use the supplied systemd service/timer after setting its checkout path to automate daily local backups; configure your own encrypted off-host transfer. For a real restore, stop API/worker/web, preserve the damaged database, restore a selected verified backup into a new database, point DB_NAME at it, migrate, run smoke tests and then reopen traffic. Do not restore over a live database.

## Release and verification

Commit/backup before upgrades. `docker compose -f docker-compose.production.yml up --build -d --wait` applies migrations before API startup; incompatible migrations need an explicit maintenance window. Rollback uses the previous image plus a compatible schema, or a verified database restore—not blindly downgrading a live schema.

CI pins Ubuntu 24.04, checks Python coverage and dependency advisories, tests actual PostgreSQL concurrency, builds the production containers, exercises HTTPS/cookies/SDK/jobs after API/worker restart, runs the browser scenario, and proves backup restoration. CI uses localhost certificates with verification disabled only inside the explicitly marked CI client. Real SDK/application clients must verify public TLS certificates.

Actual public DNS/certificate issuance and your host's firewall, disk capacity, backup transfer, monitoring and capacity limits still require validation on that host. External live replay is disabled by default; operator-configured HTTPS adapters require the contract and authorization described in [replay adapters](replay-adapters.md).
