# Test Plan: Personal-site API / DB Integrity

**Project:** Dmitry Zorin — QA Engineer Portfolio (API + DB Integrity companion)  
**Repository:** https://github.com/DmitryZorin/Personal-site_api-db-integrity  
**SUT:** FastAPI app (`app/`) + PostgreSQL 16 (schema in `sql/schema.sql`)  
**Test Framework:** pytest + requests + psycopg[binary]  
**Version:** 1.0  
**Date:** 2026-12-21  
**Author:** Dmitry Zorin

---

## 1. Purpose

Validate the API + database integrity requirements of the standalone FastAPI backend: HTTP contract of the REST endpoints, persistence of created rows in PostgreSQL, and database-level integrity constraints (foreign keys, CHECK constraints, NOT NULL, cascades, referential integrity).

**Goals:**
- Ensure API → DB persistence works (created tickets/projects/comments are actually stored)
- Ensure DB integrity constraints are enforced and verified (not bypassed)
- Provide traceable coverage between requirements and test cases

---

## 2. Scope

### 2.1 In Scope

| Category | Coverage |
|---|---|
| **API contract** | Status codes (201/200/204/400/404/409/422), including `GET /tickets/{id}` → 200/404; DB constraint violations mapped to 4xx (no unhandled 500s); response bodies for `POST /projects`, `GET /projects/{id}`, `POST /tickets`, `GET /tickets/{id}`, `PATCH /tickets/{id}`, `DELETE /tickets/{id}`, `GET /health` |
| **API → DB persistence** | Rows created via API are persisted in PostgreSQL with correct values (columns, timestamps) |
| **Ticket lifecycle** | Status transitions (open → in_progress → resolved) with `updated_at` advancing; delete removes ticket and cascades comments; project survives ticket deletion |
| **Validation / error paths** | Missing required fields (422), empty strings rejected at API layer (422 via Pydantic `min_length=1`), whitespace-only strings rejected at API layer (422 via validator) and DB layer (`CHECK (trim(col) <> '')` → CheckViolation → 422), non-UUID ids (422), invalid enum values → 422 (DB CHECK mapped), invalid FK → 409 (DB FK mapped), row counts unchanged after rejected operations |
| **Database constraints** | CHECK constraints (status, priority enums), NOT NULL constraints, FK constraints (orphans), `ON DELETE CASCADE`, duplicate checks (PK uniqueness, business-rule duplicates) |
| **Test isolation** | Dedicated test DB, unique data prefixes (`ps11-test-`, `ps12-test-`), deterministic cleanup (no cross-process transaction rollback) |

### 2.2 Out of Scope

| Item | Rationale |
|---|---|
| UI / browser testing | This repo is API + DB only (UI tests live in the companion E2E repo) |
| Schema migrations / DDL drift | Schema is initialized from `sql/schema.sql`; migration tooling is out of scope |
| Performance / load testing | Out of scope; DB is local / CI service container |

---

## 3. Risk Analysis & Test Prioritization

| Priority | Risk | Test Coverage | Impact if Missed |
|---|---|---|---|
| **P0** | API → DB persistence broken (data not actually stored) | PS-11 (`test_tickets_persistence.py`) | False green: tests pass while DB is empty |
| **P0** | DB constraints bypassed (FK/CHECK violations accepted) | PS-12 (`test_integrity_checks.py`) | Data corruption, constraint regressions |
| **P1** | Ticket lifecycle transitions wrong | PS-11 status transitions | Status / `updated_at` regressions unnoticed |
| **P1** | Orphan rows or duplicate data allowed | PS-12 orphan / duplicate checks | Referential integrity violated |
| **P2** | Row counts shift after rejected API operations | PS-11 rejected-operations test | Test-data leakage into DB |
| **P0** | DB constraint violations surface as unhandled 500 instead of mapped 4xx | PS-20 error mapping (`app/routers/tickets.py`, `projects.py`) | Clients cannot distinguish bad request from server error; data integrity bugs masked |
| **P2** | Whitespace-only strings accepted at API or DB layer | PS-21 (`app/schema.py`, `sql/schema.sql`, `app/routers/projects.py`) | Blank data persisted; constraint intent bypassed; test-data pollution |

**Failure Tolerance:**
- P0 failures block CI/CD pipeline merge
- P1 failures block merge (warning threshold configurable)
- P2 failures advisory only; logged for manual review

## 4. Test Environments & Viewports

### 4.1 Databases & Services

| Item | Baseline |
|---|---|
| PostgreSQL | 16 service container (`services.postgres` in CI; `docker compose up` locally) |
| DB name | `personal_site_db` (default) |
| Schema init | `sql/schema.sql` (idempotent) via `app.db.init_schema` |

### 4.2 API Server

| Item | Baseline |
|---|---|
| Command | `uvicorn app.main:app --host 0.0.0.0 --port 8000` |
| Health check | `GET /health` → `{"status":"healthy"}` |
| Env | `API_BASE_URL` (default `http://localhost:8000`) |

### 4.3 Config

| Item | Baseline |
|---|---|
| `DATABASE_URL` | PostgreSQL connection string (required) |
| Tests read env via `conftest.py` (`load_dotenv`) |

---

## 5. Test Data & Fixtures Strategy

| Data Type | Source | Notes |
|---|---|---|
| Test project / ticket / comment rows | Created per test via API (projects/tickets) or SQL (comments) | Unique prefixes: `ps11-test-` (PS-11), `ps12-test-` (PS-12) |
| Cleanup | `conftest.py` fixtures (`cleanup_tracker`, `cleanup_by_ids`, `cleanup_by_prefix`, `sweep_leftover_rows`) | Deterministic per-test cleanup; session sweep at end |

**Isolation rule:** tests never rely on cross-process DB transaction rollback. They use a dedicated test database and deterministic cleanup.

---

## 6. CI/CD Integration

### 6.1 Entry Criteria
- PostgreSQL 16 reachable via `DATABASE_URL`
- API server healthy via `API_BASE_URL`
- Schema initialised from `sql/schema.sql`
- `pytest` available (deps installed from `requirements.txt`)

### 6.2 Exit Criteria
- All P0/P1 tests pass; P2 advisory
- JUnit XML produced (`--junitxml=test-results/junit.xml`) and uploaded as artifact

### 6.3 CI Workflow
- `.github/workflows/ci.yml`: checkout → setup Python 3.12 → install deps → init schema → start API → health smoke → `pytest --junitxml=test-results/junit.xml` → upload JUnit artifact.
- Triggers: `push` to `main`/`feat/*`, `pull_request` to `main`/`feat/*`, and `workflow_dispatch` (manual dispatch with optional inputs).

---

## 7. Test Execution Strategy
- **Retries:** Local = 0, CI = 0 (no retry budget; retries are not a fix).
- **Philosophy:** a test passing on retry is failing until root cause is diagnosed.
- **No arbitrary sleeps**; API tests use `requests` with explicit timeouts; the conftest waits for API health.

### New test authoring gate (creation/rewrite only)

When a test is created or substantially rewritten:
1. Run it 3 consecutive times (`pytest <spec>::<test>`, repeating the command 3 times; or `pytest <spec>::<test> --repeat 3` if a repeat plugin such as `pytest-repeat` is installed); all 3 must pass (anti-flake stability pass).
2. Temporarily invert/corrupt its primary assertion (wrong status code, wrong persisted value, flip an equality/`pytest.raises` expectation) and confirm the mutated test FAILS with a clear diagnostic. If it passes, the test is vacuous — fix it and repeat from step 1.
3. Revert the mutation, run the unmutated test once more to confirm it passes, and verify `git diff` shows zero residual mutations before opening a PR.

This gate applies to test authorship only; routine regression runs keep the existing no-retry configuration and are not affected.

---

## 8. Database Integrity Checks (summary)
- Orphan tickets (no matching project): `LEFT JOIN ... IS NULL`
- Orphan comments (no matching ticket): `LEFT JOIN ... IS NULL`
- Duplicate PKs: `GROUP BY id HAVING COUNT(*) > 1`
- Business-rule duplicates (project names, ticket title per project)
- CHECK constraint violations (invalid status/priority)
- NOT NULL violations (missing required columns)
- Non-blank CHECK constraints: `CHECK (trim(col) <> '')` on `projects.name`, `tickets.title`, `comments.author`, `comments.content` (rejects empty and whitespace-only strings at DB level)
- Cascade: deleting a ticket removes its comments

---

## 9. Sign-Off

| Role | Name | Date |
|---|---|---|
| QA Engineer | Dmitry Zorin | 2026-12-21 |
