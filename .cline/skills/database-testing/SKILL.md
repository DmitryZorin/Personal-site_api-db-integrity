---
name: database-testing
description: >-
  Validate PostgreSQL 16 integrity constraints, schema constraints, seed data,
  migration drift detection, and query performance. Covers raw SQL via
  `psycopg[binary]` (no ORM). Use when: "database test," "integrity test," "SQL
  test," "schema validation," "seed data," "PostgreSQL." Not for: synthetic data
  generation at scale — use test-data-management; Docker/IaC test-environment
  provisioning — use test-environments; SQL injection — use security-testing.
  Related: test-data-management, test-environments, security-testing,
  ci-cd-integration.
license: MIT
metadata:
  author: kindlmann
  version: "2.0"
  category: specialized
---

<objective>
A migration that passes can still silently drop a column's data, and a query
that looks fine can lose its index — both ship to production looking fine. This
skill produces database tests that catch those: forward migration behavior,
constraint-rejection tests, deterministic seed data, drift detection, and
query-plan assertions that actually fail when the index disappears.
</objective>

## Discovery Questions

Check `.agents/qa-project-context.md` first — if it exists, use it and skip anything already answered there. Then:

1. **Database type:** PostgreSQL 16 (this repo).
2. **ORM / query builder:** raw SQL via `psycopg[binary]` (no ORM) — migrations are hand-written SQL in `sql/schema.sql`.
3. **Migration tool:** none (schema initialized idempotently via `sql/schema.sql`); migration testing is limited to constraint and integrity verification against the committed schema.
4. **Test database strategy:** dedicated test DB via `DATABASE_URL`; unique data prefixes (`ps11-test-` / `ps12-test-`); deterministic cleanup — no cross-process transaction rollback.

## Core Principles

1. **Constraints are the first line of defense.** `NOT NULL`, `UNIQUE`, `FOREIGN KEY`, and `CHECK` constraints stop bad data at the database, regardless of application code. Test that each one exists and rejects invalid data with the right error.
2. **Deterministic seed data.** Tests must produce the same result every run. Use fixed IDs and fixed timestamps, not `uuid()` / `now()` in seed data.
3. **Isolate database state per test.** Tests that share state are order-dependent and flaky. Use deterministic cleanup after every test.
4. **A performance assertion that can't fail is worthless.** Prove the test goes red when the index is dropped before trusting it green.
5. **Never hard-code credentials or connection strings.** Use environment variables (`DATABASE_URL`) and fail fast if missing.

## Data Integrity Testing

Assert that each constraint rejects invalid data at the `psycopg` level — not at the application-validation layer, which can mask a missing DB constraint:

- `NOT NULL` rejects missing required columns (`tickets.project_id`, `tickets.title`, `comments.author`, `comments.content`).
- `FOREIGN KEY` rejects dangling references (`tickets.project_id → projects.id`, `comments.ticket_id → tickets.id`).
- `CHECK` rejects out-of-range values (`status IN (...)`, `priority IN (...)`).
- `ON DELETE CASCADE` removes dependent rows (deleting a ticket cascades its comments).

Run anti-join queries (`LEFT JOIN … WHERE parent.id IS NULL`) to assert there are no orphan records pointing at deleted parents.

## Seed Data Management

Build records from deterministic generators: increment a counter for stable IDs and use fixed timestamps (`2026-01-01T00:00:00Z`, never `datetime.now()` with no argument). The test suite uses unique prefixes (`ps11-test-`, `ps12-test-`) so tests can identify and sweep their own rows across runs.

## Query Performance Testing

Run `EXPLAIN (ANALYZE, FORMAT JSON)` on critical queries, read `plan.Plan['Node Type']`, and assert it matches `/Index/` (not `Seq Scan`) and that `plan['Execution Time']` is under threshold. Query `pg_indexes` and assert the columns you rely on for lookups and range scans are actually indexed.

## Anti-Patterns

### 1. Testing against production database copies
Production data contains PII, is non-deterministic, and changes unpredictably. Use factories and seed scripts with synthetic data.

### 2. Shared database state between tests
Test A inserts a user; Test B assumes it exists; CI reorders them; Test B fails. Use deterministic cleanup after every test.

### 3. Ignoring constraint verification
Constraints are only useful if tests prove they reject invalid data. Test each NOT NULL, UNIQUE, FOREIGN KEY, and CHECK constraint explicitly.

### 4. Seeding with random data
`uuid()` and `now()` produce different data every run, making tests non-deterministic. Use fixed seeds and fixed values.

### 5. Performance assertions that can never fail
An EXPLAIN test that passes whether or not the index exists gives false confidence. Prove it goes red on a dropped index (see Verification).

## Verification

1. **Suite is green from clean:** `pytest` exits 0 against the dedicated test database with schema initialized from `sql/schema.sql`.
2. **Constraint tests have teeth:** in a scratch DB, insert invalid data for each constraint and confirm the expected `psycopg` error (`CheckViolation`, `ForeignKeyViolation`, `NotNullViolation`) is raised and no dirty row remains.
3. **EXPLAIN test has teeth:** in a scratch DB, drop the index, re-run the query-performance test, confirm it fails (planner falls back to `Seq Scan`), then restore the index and confirm it passes again.

## Done When

- A constraints test asserts a rejection (with the DB error message) for each of NOT NULL, FOREIGN KEY, and CHECK, at the `psycopg` pool level.
- An orphan-check test asserts zero orphan rows via `LEFT JOIN … WHERE parent.id IS NULL`.
- A cascade-delete test verifies `ON DELETE CASCADE` removes dependent rows at DB level.
- An EXPLAIN test asserts `Node Type` matches `/Index/` and `Execution Time` is under threshold, and has been shown to fail when the index is dropped.
- Seed data is deterministic (fixed IDs/timestamps) and re-running it produces identical state.

## Reference Files (in `references/`)

- **integrity-and-seed.md** — Constraint and referential-integrity tests, data-quality audits, deterministic factory pattern, cleanup helpers.
- **migration-tests.md** — Schema constraint verification against `sql/schema.sql`, idempotent initialization checks.
- **performance-and-docker.md** — EXPLAIN ANALYZE plan assertions, index validation, the dropped-index teeth test.

## Related Skills

- **test-data-management** — Synthetic data generation and masking at scale. Come here for in-test factories and seed scripts; go there for large realistic datasets.
- **test-environments** — Docker/IaC provisioning of test databases. This skill uses the dedicated test DB via `DATABASE_URL`; test-environments owns standing infrastructure.
- **security-testing** — SQL injection and database-level access control. This skill tests integrity and correctness, not adversarial input.
- **ci-cd-integration** — Running migration and DB test jobs in CI pipelines and provisioning test databases in GitHub Actions.
- **api-testing** — API contract tests that assert persistence directly in the database via `psycopg`.
