# Development rules

- Keep the API a modular monolith. Authorize every project query through membership or a scoped API key.
- Hash passwords and API keys. Never log secrets. Redact captured payloads recursively.
- Use UTC, decimal money, validated input and transactional ingestion. Unknown prices are null.
- Keep the frontend in React with JavaScript/JSX and Vite. Display empty/error/loading states and real API data.
- Run `python -m pytest backend/tests`, `python -m ruff check backend packages/python-sdk`, and frontend lint/tests/build after changes.
- Document unsupported behavior; do not create pretend integrations or claim unexecuted checks.
- SQLite is a developer/test fallback. PostgreSQL is the container deployment database.
