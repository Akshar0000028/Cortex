# Configured live agent replay

Recorded replay never executes tools. Local live replay executes only the three deterministic built-in workflows. External live replay requires a server-operator-configured HTTPS adapter; Cortex does not execute uploaded code or arbitrary commands.

## Configure an adapter

```text
REPLAY_ALLOWED_HOSTS=agents.example.com
REPLAY_AUTH_TOKEN=replace-with-a-private-agent-token
REPLAY_ADAPTERS_JSON=[{"name":"remote-support","url":"https://agents.example.com/replay","side_effecting":true,"auth_env":"REPLAY_AUTH_TOKEN"}]
```

The production Compose file passes these variables to the API and worker. Keep the token in your private environment. Additional named authentication variables require an explicit Compose environment override. No token or adapter URL is returned by GET /v1/replay-adapters.

The adapter name must start with remote-. Explicitly declare whether it can perform external side effects. Use endpoints that you own and trust; Cortex cannot prove that a remote implementation obeys its declaration. All endpoints must use HTTPS port 443, an operator-allowlisted hostname and public DNS addresses. Private/loopback/metadata addresses, URL credentials and redirects are rejected. DNS is resolved and pinned at call time, with certificate verification using the original hostname.

## Adapter protocol

Cortex POSTs JSON containing input, original_trace_id, request_id and configuration. It sends Idempotency-Key equal to request_id, and optionally Authorization: Bearer TOKEN. The adapter must deduplicate by that key and return HTTP 200 with `{ "trace": ... }`, using the same completed trace/span schema as /v1/ingest. Include timezone-aware timestamps, actual durations, visible input/output, all parents and explicitly reported usage. Never include hidden model reasoning or credentials.

Cortex validates and redacts the returned trace, assigns fresh trace/span IDs, remaps parents and stores it in the same authorized project with environment replay. Responses are capped at one MB and connections use timeouts. Adapter errors, redirects and incomplete relationships are rejected. Costs use configured historical prices; unsupported models remain unpriced.

## Authorization and uncertainty

Call POST /v1/traces/{id}/replay with mode=live, adapter, input, configuration and a unique request_id. Side-effecting adapters additionally require authorize_side_effects=true and an owner/admin role. The frontend presents an explicit checkbox and prevents duplicate submissions while a request is pending.

Cortex persists the request before contacting the adapter. Reusing the same ID and inputs returns the stored result; reusing it with different inputs returns 409. If the API/adapter crashes or times out, Cortex marks the outcome unknown and does not repeat the external operation automatically. The operator must inspect the agent service before deliberately choosing a new request ID. This is not an exactly-once guarantee across independent systems; the adapter must implement idempotency too.

The adapter contract, DNS pinning, authorization, result remapping and uncertain-outcome behavior are tested locally. Real provider/agent accounts require operator configuration and a staging smoke test before use with side-effecting production workflows.
