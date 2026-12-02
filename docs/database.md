# Database

Production configuration uses PostgreSQL through psycopg. SQLite exists for native development and tests. SQLAlchemy JSON columns use portable JSON in this initial schema; specialized JSONB indexes are follow-on work.

```mermaid
erDiagram
    USERS ||--o{ AUTH_SESSIONS : owns
    USERS ||--o{ MEMBERSHIPS : holds
    PROJECTS ||--o{ MEMBERSHIPS : grants
    PROJECTS ||--o{ API_KEYS : scopes
    PROJECTS ||--o{ TRACES : stores
    TRACES ||--o{ SPANS : contains
    PROJECTS ||--o{ RECORDS : stores
    SPANS {
      string id PK
      string trace_id FK
      string project_id FK
      string parent_id "late arrivals allowed"
      decimal cost "nullable when unpriced"
    }
```

`records.kind` distinguishes audits, datasets, evaluations, replay runs, alert rules and alert events. Those features are implemented as project-scoped JSON records rather than a complete normalized schema. Parent IDs deliberately lack a database foreign key to support out-of-order arrival; ingestion validates cross-trace parents and cycles, including late-parent conflicts. Concurrent requests require further locking/serialization hardening before high-volume distributed ingestion.

Migrate from `backend` with `python -m alembic upgrade head`. Revision 0001 bootstraps the current metadata. Future schema changes should use explicit migrations rather than modifying 0001 or relying on `create_all`. Production Compose disables automatic schema creation.
