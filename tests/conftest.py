"""Pytest fixtures and helpers for Slice B API + DB persistence tests.

Design rules (see README section "Test isolation"):
* The API is called over HTTP with ``requests`` against a running server
  (``API_BASE_URL``). Tests do NOT rely on cross-process DB transaction rollback.
* Database assertions go straight to PostgreSQL via ``psycopg``
  (``DATABASE_URL``) against a dedicated test database.
* Every test creates uniquely prefixed rows and cleans them up deterministically,
  so tests are repeatable and leave no leftover test rows.

Environment variables:
    DATABASE_URL  - psycopg connection string for the dedicated test DB.
    API_BASE_URL  - base URL of the running FastAPI server.
A local ``.env`` file is loaded automatically if present (it is never committed).
"""

from __future__ import annotations

import os
import time
from collections.abc import Generator
from typing import Any

import psycopg
import pytest
import requests
from dotenv import load_dotenv

load_dotenv()

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000").rstrip("/")
DATABASE_URL = os.getenv("DATABASE_URL", "")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL environment variable is not set")

# Prefix stamped on every test-generated name/title/content so tests can
# identify and sweep their own rows across runs.
TEST_NAME_PREFIX = "ps11-test-"


def get_db_connection() -> psycopg.Connection:
    """Open a psycopg connection to the test database.

    Autocommit is enabled so rows written by test helpers are immediately
    visible to the API server (another process).
    """
    conn = psycopg.connect(DATABASE_URL)
    conn.autocommit = True
    return conn


def count_rows(conn: psycopg.Connection, table: str) -> int:
    """Return COUNT(*) for *table* (helper for 'row count unchanged' assertions)."""
    with conn.cursor() as cur:
        cur.execute(f"SELECT COUNT(*) FROM {table}")  # table is an internal constant
        return int(cur.fetchone()[0])


def cleanup_by_ids(conn: psycopg.Connection, table: str, ids: list[Any]) -> None:
    """Delete rows by primary key; silent no-op for already-deleted / empty ids."""
    if not ids:
        return
    with conn.cursor() as cur:
        for row_id in ids:
            cur.execute(f"DELETE FROM {table} WHERE id = %s", (str(row_id),))


def cleanup_by_prefix(
    conn: psycopg.Connection, table: str, column: str, prefix: str
) -> int:
    """Delete rows where *column* starts with *prefix*; return rows deleted."""
    with conn.cursor() as cur:
        cur.execute(f"DELETE FROM {table} WHERE {column} LIKE %s", (f"{prefix}%",))
        return cur.rowcount


def sweep_leftover_rows(conn: psycopg.Connection, prefix: str = TEST_NAME_PREFIX) -> None:
    """Safety sweep: remove leftover test rows, child tables first."""
    cleanup_by_prefix(conn, "comments", "content", prefix)
    cleanup_by_prefix(conn, "tickets", "title", prefix)
    cleanup_by_prefix(conn, "projects", "name", prefix)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session")
def db_conn() -> Generator[psycopg.Connection, None, None]:
    """Session-wide psycopg connection (autocommit). Closed after the session."""
    conn = get_db_connection()
    try:
        yield conn
    finally:
        conn.close()


@pytest.fixture
def db_cursor(db_conn: psycopg.Connection) -> Generator[psycopg.Cursor, None, None]:
    """Cursor bound to the session connection; changes persist (autocommit)."""
    with db_conn.cursor() as cur:
        yield cur


@pytest.fixture
def cleanup_tracker(db_conn: psycopg.Connection):
    """Register ``(table, ids)`` created during a test; delete them on teardown.

    Deterministic per-test cleanup: rows are removed even when the test fails,
    so no leftover data accumulates in the dedicated test DB.
    """
    registry: list[tuple[str, list[str]]] = []

    def register(table: str, ids: list[Any]) -> None:
        if ids:
            registry.append((table, [str(row_id) for row_id in ids]))

    yield register

    for table, ids in reversed(registry):
        cleanup_by_ids(db_conn, table, ids)


@pytest.fixture(scope="session", autouse=True)
def wait_for_api_ready() -> None:
    """Wait for the API to report healthy before any test runs.

    Fails the whole session if the server is unreachable instead of timing out
    individually in every test.
    """
    last_error: Exception | None = None
    for _ in range(30):
        try:
            response = requests.get(f"{API_BASE_URL}/health", timeout=2)
            if response.status_code == 200 and response.json().get("status") == "healthy":
                return
        except (requests.RequestException, ValueError) as exc:
            last_error = exc
        time.sleep(1)
    raise RuntimeError(f"API at {API_BASE_URL} did not become healthy: {last_error}")


@pytest.fixture(scope="session", autouse=True)
def sweep_test_rows_after_session(db_conn: psycopg.Connection) -> Generator[None, None, None]:
    """Safety sweep of any prefixed test rows left in the DB after the session."""
    yield
    sweep_leftover_rows(db_conn)


def pytest_collection_modifyitems(config, items):
    """Ensure cleanup-verification test runs last, regardless of name ordering.

    Moves ``test_no_ps12_rows_remain_after_test_session`` to the end of the
    collected items so it always executes after all other PS-12 tests have
    completed and cleaned up their rows.
    """
    last_test_name = "test_no_ps12_rows_remain_after_test_session"
    for i, item in enumerate(items):
        if item.name == last_test_name:
            items.insert(len(items), items.pop(i))
            break
