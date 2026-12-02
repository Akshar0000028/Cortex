# Contributing

Read AGENTS.md and PLAN.md. Keep changes scoped and use the existing modular monolith. Add behavior tests for authorization, ingestion invariants and analysis algorithms. Never commit credentials, generated databases or node_modules. Use JavaScript/JSX for the React frontend and validated Pydantic schemas for the backend. The secondary TypeScript SDK remains separately typed.

Run backend tests and Ruff, frontend ESLint/Vitest/build, then Playwright when changing a critical workflow. Use a disposable PostgreSQL database for production-path integration testing. Include actual results and limitations in your PR. Do not claim benchmarks from a different environment.

For migrations, add a new explicit revision. Never edit an already released migration. For pricing updates, preserve historical effective-date entries. For provider adapters, test against the provider client's public response schema and never collect hidden reasoning fields.
