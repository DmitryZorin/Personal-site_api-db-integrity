# Performance & Docker — Database Testing (PostgreSQL 16)

## EXPLAIN ANALYZE plan assertions

Run `EXPLAIN (ANALYZE, FORMAT JSON)` on critical queries, read `plan.Plan['Node Type']`, and assert it matches `/Index/` (not `Seq Scan`) and that `plan['Execution Time']` is under threshold.

```python
def test_critical_query_uses_index(db_cursor):
    db_cursor.execute(
        "EXPLAIN (ANALYZE, FORMAT JSON) "
        "SELECT * FROM tickets WHERE project_id = %s",
        (some_project_id,),
    )
    plan = db_cursor.fetchone()[0][0]
    node_type = plan["Plan"]["Node Type"]
    exec_time = plan["Plan"]["Execution Time"]
    assert "Index" in node_type, f"expected index scan, got {node_type}"
    assert exec_time < 100, f"too slow: {exec_time}ms"
```

## Index validation

Query `pg_indexes` and assert the columns you rely on for lookups and range scans are actually indexed:

```python
def test_indexes_present(db_cursor):
    db_cursor.execute(
        "SELECT indexname FROM pg_indexes WHERE tablename = 'tickets'"
    )
    indexes = {row[0] for row in db_cursor.fetchall()}
    assert any("project_id" in idx for idx in indexes), "project_id not indexed"
```

## The dropped-index teeth test

A performance assertion that can't fail is worthless. Prove the EXPLAIN test goes red when the index is dropped:

1. In a scratch DB, `DROP INDEX <index_name>`.
2. Re-run the query-performance test — confirm it **fails** (planner falls back to `Seq Scan`).
3. Restore the index and confirm it passes again.

## Slow query detection

Seed realistic volume (10K+ rows), then measure execution time with `time.perf_counter()` and assert critical queries (dashboard aggregations with JOINs, GROUP BY, ORDER BY) complete under a threshold (e.g. 100ms).

## Docker-based test database (CI uses Postgres 16 service container)

The CI workflow (`.github/workflows/ci.yml`) starts a `postgres:16` service container. Locally, use Docker Compose:

```yaml
# docker-compose.yml (repo baseline — Postgres only)
services:
  postgres:
    image: postgres:16
    environment:
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: postgres
      POSTGRES_DB: personal_site_db
    ports:
      - 5432:5432
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres -d personal_site_db"]
      interval: 5s
      timeout: 5s
      retries: 5
```

Set `DATABASE_URL=postgresql://postgres:postgres@localhost:5432/personal_site_db` and run the FastAPI app natively on Windows (the compose file runs **only** PostgreSQL).

**Preferred (2026):** Testcontainers (`@testcontainers/postgresql`) for programmatic container lifecycle, auto-cleanup, and parallel execution with distinct ports. Hand-rolled compose is still valid but requires port-conflict bookkeeping.

Chain scripts in CI: schema init → API smoke → pytest → upload JUnit artifact.

## Anti-Patterns

- **Performance assertions that can never fail** — prove the EXPLAIN test goes red on a dropped index (see teeth test above).
- **Testing against production database copies** — PII, non-deterministic; use the dedicated test DB.
- **Ignoring job timeouts** — a stuck test can hold a runner for hours; set `timeout-minutes` on every CI job.
