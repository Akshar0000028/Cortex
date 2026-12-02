# Security

Passwords use scrypt with random salts; session and API key tokens use cryptographic randomness and are persisted only as SHA-256 digests. Sessions expire after seven days and logout deletes the server session. API keys grant only ingestion into their project and are shown once on creation. Rotation currently means create a replacement, update applications, then revoke the previous key.

Reads check project membership, including span inspection, analytics, diagnosis, diff, SSE and replay. Owner/admin create and revoke keys; viewers cannot mutate. Owners can grant admin/developer/viewer roles to registered users in Settings. Organization grouping does not implicitly grant project access. Ingestion rejects trace/span collisions across projects and relationships across traces. PostgreSQL row-level security is not yet configured; authorization is application-enforced.

Cookie security uses HttpOnly and SameSite=Lax. Set COOKIE_SECURE=true behind HTTPS. Mutating requests with an Origin header must match CORS_ORIGINS. Requests without Origin remain available for non-browser clients. Deploy only behind a trusted reverse proxy and exact origins; distributed throttling and per-account login protection remain hardening work.

Payloads are recursively redacted before storage. No private model reasoning is collected. Treat stored inputs as untrusted: React escapes text and JSON is rendered as text; diagnostics never execute or promote captured text to instructions. No webhooks are sent and no arbitrary tool execution is supported. The three live replay adapters execute only allowlisted local in-memory functions, without external effects.

Rate limits are process-local and use memory; replace them with a shared bounded store before scaling. Schema validation rejects negative tokens/durations and timezone-naive timestamps. Full timestamp freshness policy, centralized audit retention and encrypted payload storage remain follow-on work. Configure database backups, disk encryption, retention and credential revocation operationally.

`scripts/retention.py --days 30` is a dry run. `--apply` explicitly deletes eligible traces/spans. Test retention on backups first. Evaluation/replay/audit records require a separate lifecycle policy.

Run `npm audit` and a Python dependency audit in CI or your security pipeline. A passing test suite is not a security certification.
