"""Database connection and schema initialization helpers.

Uses raw SQL via psycopg (no ORM). Reads DATABASE_URL from environment.
"""

from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path

import psycopg


@contextmanager
def get_connection():
    """Yield a psycopg connection using DATABASE_URL env var, closing it on exit.

    In psycopg v3, ``with conn::`` only manages transactions; it does *not*
    close the connection. This wrapper ensures every connection is released
    back to the pool after use, preventing connection leaks that eventually
    exhaust PostgreSQL's max_connections and cause API timeouts.
    """
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL environment variable is not set")
    conn = psycopg.connect(database_url)
    try:
        yield conn
    finally:
        conn.close()


def init_schema(conn: psycopg.Connection, schema_path: str | Path | None = None) -> None:
    """Execute the schema SQL file against the given connection.

    Idempotent: the SQL uses CREATE TABLE IF NOT EXISTS, so this is safe
    to run on every application startup.
    """
    if schema_path is None:
        schema_path = Path(__file__).resolve().parent.parent / "sql" / "schema.sql"
    schema_path = Path(schema_path)

    if not schema_path.is_file():
        raise FileNotFoundError(f"Schema file not found: {schema_path}")

    sql = schema_path.read_text(encoding="utf-8")
    with conn.cursor() as cur:
        cur.execute(sql)
    conn.commit()