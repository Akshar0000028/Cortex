# Benchmarks

Targets remain goals: 1,000 spans/s, SDK enqueue P95 below 10 ms, analytics P95 below 500 ms, visibility within three seconds, one-million-span dataset and 80% core coverage. None is assumed achieved.

`CORTEX_API_KEY=... python scripts/benchmark.py --batches 20 --spans 50` measures sequential HTTP ingestion and prints platform, Python, logical CPU count, dataset size, elapsed time, throughput and request P50/P95. Run against an isolated project; benchmark telemetry is labeled environment `benchmark`.

Measured locally on Windows 11 build 26200, Python 3.12.6, 12 logical CPUs, SQLite and loopback HTTP: 20 sequential batches of 50 spans (1,000 spans total), 2.217 seconds, **450.98 spans/s**, request P50 **107.29 ms**, request P95 **125.42 ms**. This does not reach the 1,000 spans/s target and is not a PostgreSQL result. No million-span dataset, production concurrency, analytics latency, SDK overhead or coverage target has been measured.

The initial implementation used per-span ORM queries. Whole-window in-memory aggregation remains a scaling bottleneck requiring SQL-based optimization.

After replacing per-span relationship queries with batch preloading, a repeat with the same local workload measured **897.18 spans/s**, **1.115 s** elapsed, request P50 **59.14 ms** and P95 **66.42 ms**. This remains below the target; the two runs are small sequential samples, not a controlled production performance study. Whole-window in-memory aggregation remains a scaling limit.

These measurements precede production hardening and are not throughput claims for the current release. Analytics now aggregates counts/cost/tokens in SQL and loads bounded payload details; percentile calculation still loads one duration per trace. Shared throttling, locking and storage budgets change throughput and must be included in a PostgreSQL capacity test on the target host.

`scripts/load-test.js` provides a k6 constant-arrival workload targeting 20 batches/s × 50 spans for one minute. It has not been executed here. Use an isolated project, configure the API rate limit for the test, and run `k6 run scripts/load-test.js` with CORTEX_ENDPOINT and CORTEX_API_KEY in the environment. A million-span test and hardware/resource profiling are still required.
