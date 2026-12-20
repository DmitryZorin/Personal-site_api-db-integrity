# Pytest Setup — API Testing (FastAPI + requests + psycopg)

## pytest.ini (repo baseline)

```ini
[pytest]
python_files = test_*.py
python_classes = Test*
python_functions = test_*
addopts = -v --tb=short
```

## Environment requirements (fail fast if missing)

Tests read env via `conftest.py` (`load_dotenv`). Required variables:

| Variable | Purpose | Default |
|----------|---------|---------|
| `DATABASE_URL` | psycopg connection string for the dedicated test DB | (required — no default) |
| `API_BASE_URL` | Base URL of the running FastAPI server | `http://localhost:8000` |

`conftest.py` raises `RuntimeError` if `DATABASE_URL` is unset, so misconfigured runs fail immediately rather than silently skipping.

## requests client pattern

Tests drive the API over HTTP with `requests` against a running server:

```python
import requests
from conftest import API_BASE_URL

PROJECTS_URL = f"{API_BASE_URL}/projects"
TICKETS_URL = f"{API_BASE_URL}/tickets"

response = requests.post(PROJECTS_URL + "/", json={...}, timeout=10)
assert response.status_code == 201
body = response.json()
```

Always use an explicit `timeout=` to avoid hanging on a stuck server.

## psycopg DB connection pattern

Direct DB assertions bypass the API to verify actual persistence:

```python
import psycopg
from conftest import get_db_connection, count_rows

conn = get_db_connection()  # autocommit enabled
with conn.cursor() as cur:
    cur.execute("SELECT COUNT(*) FROM tickets WHERE title LIKE %s", (f"{prefix}%",))
    count = cur.fetchone()[0]
```

`get_db_connection()` opens an autocommit connection so rows written by test helpers are immediately visible to the API server (another process).

## Fixtures (conftest.py)

| Fixture | Scope | Purpose |
|---------|-------|---------|
| `db_conn` | session | Session-wide psycopg connection (autocommit) |
| `db_cursor` | function | Cursor bound to the session connection |
| `cleanup_tracker` | function | Register `(table, ids)` created during a test; deletes them on teardown |
| `wait_for_api_ready` | session, autouse | Waits for `GET /health` → `{"status":"healthy"}` before any test runs |
| `sweep_test_rows_after_session` | session, autouse | Safety sweep of prefixed test rows after the session |

## Test isolation rule

Tests never rely on cross-process DB transaction rollback. They use a dedicated test database (`DATABASE_URL`) and deterministic cleanup (`cleanup_tracker` registers rows; teardown deletes them even when the test fails).

## Conventions

- Every test row uses a unique prefix (`ps11-test-` for PS-11 persistence, `ps12-test-` for PS-12 integrity) so tests can identify and sweep their own rows.
- Assertions on HTTP responses: status code, response body shape, headers.
- Assertions on DB state: direct `SELECT` via `psycopg` after every write.
- No `time.sleep` — use explicit timeouts and wait-for-condition patterns.
