# Architecture

The first implementation is a modular monolith. FastAPI dependencies enforce session identity and membership before querying project data. Ingestion uses a separate, ingestion-only project API key. SQLAlchemy binds parameters; all trace queries are scoped before aggregation or output.

The frontend proxies `/api/*` to FastAPI. This keeps cookies same-origin and avoids embedding credentials in the frontend. TanStack Query owns remote state; local React state owns ephemeral selections. Radix dialogs provide focus containment. React Flow visualizes execution relationships; TanStack Table renders traces; Recharts displays stored metrics.

```mermaid
sequenceDiagram
    participant A as Instrumented agent
    participant Q as SDK queue
    participant I as Ingestion API
    participant D as Database
    participant W as Dashboard
    A->>Q: Completed trace with nested spans
    Q->>I: Bounded batch with API key
    I->>I: Validate, redact, authorize, reject cycles
    I->>D: Transactional trace/span insert
    D-->>I: Commit
    I-->>Q: Accepted span count
    W->>I: Authenticated query / polling-backed SSE
    I->>D: Project-scoped query
    I-->>W: Stored telemetry
```

The SDK exports completed root traces; streaming unfinished spans is not implemented. SSE sends refresh notifications every two seconds and releases the initial database transaction. Production rate limits are shared PostgreSQL counters. SQL analytics avoids loading all payloads in a time window, though percentile calculation still loads one duration per selected trace. A durable leased worker processes evaluations/webhooks and runs scheduled alerts/retention.

```mermaid
flowchart TD
    Start[Local research input] --> Plan[Plan visible workflow steps]
    Plan --> Retrieve[Retrieve local documents]
    Retrieve --> Compose[Compose deterministic response]
    Compose --> Validate[Validate nonempty output]
    Validate --> Result[Store fresh execution spans]
    Retrieve --> Failure[Capture visible exception]
    Failure --> Result
```

Diagnostics use deterministic rules and never interpolate trace data into instructions. Comparison aligns spans by ancestor kind/name path and an occurrence ordinal sorted by start time and ID; IDs are not alignment keys. Repeated identical sibling names are inherently ambiguous and order shifts may misalign them.

Recorded replay copies captured results and timing into a new trace, remaps every span ID and parent reference, and stores the original reference. It executes no tools. Copied usage is historical, not newly charged usage; recorded replays use a separate environment and are excluded from default analytics. Selecting that environment explicitly displays the copied values for inspection.
