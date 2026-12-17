"""FastAPI application entry point.

Initialises the database schema on startup and includes all API routers.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI

from app.db import get_connection, init_schema
from app.routers import health, projects, tickets

app = FastAPI(
    title="Personal-site API",
    description="API + DB integrity scaffold (PS-10)",
    version="0.1.0",
)

# Include routers
app.include_router(health.router)
app.include_router(projects.router)
app.include_router(tickets.router)


@app.on_event("startup")
def _init_schema_on_startup() -> None:
    """Run schema initialization on application startup."""
    schema_path = Path(__file__).resolve().parent.parent / "sql" / "schema.sql"
    conn = get_connection()
    try:
        init_schema(conn, schema_path)
    finally:
        conn.close()