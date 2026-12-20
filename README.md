# Personal-site API / DB Integrity

![CI](https://github.com/DmitryZorin/Personal-site_api-db-integrity/actions/workflows/ci.yml/badge.svg)

Scaffold for the **PS-10** ticket: a minimal FastAPI backend backed by PostgreSQL
(raw SQL via `psycopg[binary]`, no ORM) with CI on GitHub Actions.

> **Repository:** `Personal-site_api-db-integrity` (standalone).
> Do **not** modify `Personal-site` or `Personal-site_QA`.

---

## Stack

| Layer | Choice |
|-------|--------|
| Language | Python 3.12+ |
| Web framework | FastAPI |
| Database | PostgreSQL |
| DB driver | `psycopg[binary]` (raw SQL, no ORM) |
| Tests | `pytest` + `requests` + `psycopg[binary]` |
| Schema | `sql/schema.sql` (idempotent `CREATE TABLE IF NOT EXISTS`) |

---

## Database schema

Three tables in `sql/schema.sql`:

| Table | PK | FKs | Notes |
|-------|----|-----|-------|
| `projects` | `id` (UUID) | — | name, description, timestamps |
| `tickets` | `id` (UUID) | `project_id` → `projects.id` `ON DELETE CASCADE` | title, status, priority, description, timestamps |
| `comments` | `id` (UUID) | `ticket_id` → `tickets.id` `ON DELETE CASCADE` | author, content, created_at |

`status` is constrained to `open \| in_progress \| resolved \| closed`.
`priority` is constrained to `low \| medium \| high \| critical`.
All timestamp columns are `TIMESTAMPTZ`.

---

## Run modes

### Option A — Native PostgreSQL on Windows (no Docker)

1. **Install PostgreSQL** (e.g. from https://www.postgresql.org/download/windows/).
2. **Create a database** (example):
   ```powershell
   createdb -U postgres personal_site_db
   ```
3. **Clone this repo and create a virtual environment:**
   ```powershell
   git clone https://github.com/DmitryZorin/Personal-site_api-db-integrity.git
   cd Personal-site_api-db-integrity
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
4. **Configure environment:**
   ```powershell
   copy .env.example .env
   # Edit .env if your local Postgres credentials differ
   ```
   Then load it (PowerShell):
   ```powershell
   Get-Content .env | ForEach-Object { if ($_ -match '^([^=]+)=(.*)$') { [System.Environment]::SetEnvironmentVariable($matches[1], $matches[2], 'Process') } }
   ```
   Or simply set `DATABASE_URL` and `API_BASE_URL` before running the app.
5. **Run the API:**
   ```powershell
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```
   The schema is initialised automatically on startup.

6. **Verify:**
   ```powershell
   curl http://localhost:8000/health
   # → {"status":"healthy"}
   ```

### Option B — Docker Compose (Postgres only)

The compose file runs **only** PostgreSQL. The FastAPI app still runs natively on Windows.

1. **Start Postgres:**
   ```powershell
   docker compose up -d
   ```
2. **Set `DATABASE_URL`** to point at the container:
   ```text
   DATABASE_URL=postgresql://postgres:postgres@localhost:5432/personal_site_db
   API_BASE_URL=http://localhost:8000
   ```
3. **Install deps and run the app** (same as Option A, steps 3–6).

---

## API endpoints (Slice A)

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | Health check |
| `POST` | `/projects` | Create a project (seed data) |
| `GET` | `/projects/{id}` | Get a project by ID |
| `POST` | `/tickets` | Create a ticket |
| `PATCH` | `/tickets/{id}` | Partially update a ticket |
| `DELETE` | `/tickets/{id}` | Delete a ticket (cascades to comments) |

---

## CI

`.github/workflows/ci.yml` runs on every push/PR:

1. Starts a PostgreSQL 16 service container (`services.postgres`).
2. Installs Python dependencies.
3. Initialises the schema from `sql/schema.sql`.
4. Runs a smoke check (`curl` against `/health`).
5. Runs `pytest` for both persistence tests (`test_tickets_persistence.py`) and integrity checks (`test_integrity_checks.py`).

## QA Documentation & Agent Rules

This repository follows the standardized QA documentation and agent-rule structure shared across the portfolio QA ecosystem.

| Document | Purpose | Location |
|---|---|---|
| Agent instructions | Canonical rules for AI agents editing this repo (repo verification, workflow, commands, security/privacy, Definition of Done) | [`AGENTS.md`](AGENTS.md) |
| QA project context | SUT snapshot, 3-table schema, endpoints, test scope, team maturity | [`.agents/qa-project-context.md`](.agents/qa-project-context.md) |
| Test plan | Purpose, scope, risk analysis, environments, fixtures, CI/CD, execution strategy | [`docs/qa/TEST_PLAN.md`](docs/qa/TEST_PLAN.md) |
| Test cases | Traceability matrix mapped to every test in `tests/` | [`docs/qa/TEST_CASES.md`](docs/qa/TEST_CASES.md) |
| Pending tasks | QA task tracker with stage key and rules | [`docs/qa/PENDING_TASKS.md`](docs/qa/PENDING_TASKS.md) |

The full traceability matrix (TC-DB-001 to TC-DB-023) covers 100% of tests in `tests/test_tickets_persistence.py` (PS-11 persistence) and `tests/test_integrity_checks.py` (PS-12 integrity).

---

## Test isolation guidance

Tests must **not** rely on cross-process DB transaction rollback when calling HTTP
endpoints via `requests`. Instead:

* Use a **dedicated test database** (separate `DATABASE_URL`).
* Generate **unique IDs / data** per test run.
* Perform **deterministic cleanup** (e.g. `DELETE` known rows by ID) in test
  teardown or fixtures.

This keeps HTTP-based integration tests hermetic and repeatable.

---

## Related Repositories / Ecosystem

This repository is the API + Database Integrity layer of a public portfolio ecosystem:

- **Live portfolio site (SUT):** https://dmitry-zorin-qa.vercel.app
- **E2E & Accessibility test suite:** https://github.com/DmitryZorin/Personal-site_QA

---

## Project structure

```
Personal-site_api-db-integrity/
├── .env.example
├── .gitignore
├── docker-compose.yml
├── pytest.ini
├── README.md
├── requirements.txt
├── sql/
│   └── schema.sql
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── db.py
│   └── schema.py
│   └── routers/
│       ├── __init__.py
│       ├── health.py
│       ├── projects.py
│       └── tickets.py
└── .github/
    └── workflows/
        └── ci.yml
```