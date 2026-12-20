# QA Project Context — Personal-site_api-db-integrity

**Session:** `2026-12-21 - docs - standardize-qa-agents-and-skills`  
**Plan:** `docs/qa/TEST_PLAN.md`

## 1. Project Snapshot
- **Owner:** Dmitry Zorin (Ramat Gan, Israel) — ISTQB® Certified QA Engineer
- **Repository:** https://github.com/DmitryZorin/Personal-site_api-db-integrity (public)
- **SUT:** FastAPI backend + PostgreSQL 16 (raw SQL, no ORM) under test
- **Env:** `DATABASE_URL` (PostgreSQL connection string), `API_BASE_URL` (default `http://localhost:8000`)
- **Test framework:** pytest + requests + psycopg[binary]
- **Test URL:** local FastAPI server at `http://localhost:8000` (overridable via `API_BASE_URL`)

## 2. SUT (System Under Test) — Key Elements for Test Code

| Element | Test Relevance |
|---|---|
| `GET /health` | Health check; tests wait for `{"status":"healthy"}` before running |
| `POST /projects` | Create project; response 201 + persisted row in `projects` |
| `GET /projects/{id}` | Get project by ID; 200 or 404 |
| `POST /tickets` | Create ticket; response 201 + persisted row in `tickets` |
| `PATCH /tickets/{id}` | Status transitions (open → in_progress → resolved); 200 |
| `DELETE /tickets/{id}` | Delete ticket; 204; comments cascade |
| Tables: `projects`, `tickets`, `comments` | Schema in `sql/schema.sql`: UUID PKs, FKs (`tickets.project_id → projects.id ON DELETE CASCADE`, `comments.ticket_id → tickets.id ON DELETE CASCADE`), CHECK constraints (`status`, `priority`), NOT NULL on required columns |
| `status` constrained to | `open \| in_progress \| resolved \| closed` |
| `priority` constrained to | `low \| medium \| high \| critical` |
| Test isolation | Dedicated test DB via `DATABASE_URL`; unique data prefixes (`ps11-test-` / `ps12-test-`); deterministic cleanup (no cross-process DB transaction rollback) |

## 3. QA Standards to Follow (from installed skills)
- **api-testing:** Drive base URL via env vars (fail fast if required vars missing); one behavior per test; Arrange–Act–Assert; validate status codes, response contracts, business fields, error/edge cases.
- **database-testing:** Validate CHECK constraints, NOT NULL, FKs, cascade deletes, orphan checks (`LEFT JOIN ... IS NULL`), duplicate checks (`GROUP BY ... HAVING COUNT(*) > 1`).
- **AGENTS.md §7:** Tests independent and order-agnostic; no arbitrary sleeps; reserve retries for infrastructure recovery.

## 4. Team Maturity & Scope
- **team_maturity:** startup — single PostgreSQL service container, one API server, pytest suite (2 test files: `test_tickets_persistence.py` / PS-11 persistence, `test_integrity_checks.py` / PS-12 integrity), basic CI on push/PR.
- **Single SUT**, Python 3.12, raw SQL.
- **CI entry:** `pytest` with JUnit XML output; schema initialised from `sql/schema.sql` before tests.
- **CI exit:** all tests pass; failures block the run.

## 5. Files Already Created (Phase 0 complete)
- `app/` — FastAPI app (`main.py`, `db.py`, `schema.py`, `routers/health.py`, `projects.py`, `tickets.py`)
- `sql/schema.sql` — 3 tables (idempotent)
- `tests/` — `conftest.py` (fixtures), `test_tickets_persistence.py` (PS-11 persistence), `test_integrity_checks.py` (PS-12 integrity)
- `.github/workflows/ci.yml` — Postgres 16 service container, schema init, API startup, pytest with JUnit XML
- `.gitignore` — covers `.venv/`, `.pytest_cache/`, `.env`, `test-results/`, `*.log`

## 6. Phases Remaining
1. Standardized agent rules (`AGENTS.md`) and project context (`.agents/qa-project-context.md`) — **done**.
2. Standardized QA documentation (`docs/qa/TEST_PLAN.md`, `TEST_CASES.md`, `PENDING_TASKS.md`) — **in progress**.
3. Reusable skills under `.cline/skills/` (api-testing, database-testing, ci-cd-integration, test-planning, test-reliability, qa-report-humanizer) — **Part 2**.
4. README pointer to QA docs and agent rules — **in progress**.
