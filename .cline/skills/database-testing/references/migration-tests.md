# Migration Tests — Database Testing (PostgreSQL 16)

## Schema constraint verification against `sql/schema.sql`

This repo has no migration tool (schema is initialized idempotently via `sql/schema.sql` with `CREATE TABLE IF NOT EXISTS`). Migration testing is therefore limited to verifying the committed schema constraints and idempotent initialization.

### Verify schema initializes cleanly

```python
from app.db import get_connection, init_schema
from pathlib import Path

def test_schema_init_idempotent(db_conn):
    schema_path = Path(__file__).parent.parent / "sql" / "schema.sql"
    with get_db_connection() as conn:
        init_schema(conn, schema_path)  # run twice — should not error
        init_schema(conn, schema_path)

    # Verify all 3 tables exist
    with db_conn.cursor() as cur:
        cur.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'public' "
            "AND table_name IN ('projects', 'tickets', 'comments')"
        )
        tables = {row[0] for row in cur.fetchall()}
    assert tables == {"projects", "tickets", "comments"}
```

### Verify constraints exist

Query `information_schema` and `pg_constraint` to assert each constraint is present:

```python
def test_constraints_present(db_cursor):
    # CHECK on tickets.status
    db_cursor.execute(
        "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
        "WHERE conname = 'tickets_status_check'"
    )
    defn = db_cursor.fetchone()[0]
    assert "status" in defn and "open" in defn and "closed" in defn

    # CHECK on tickets.priority
    db_cursor.execute(
        "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
        "WHERE conname = 'tickets_priority_check'"
    )
    defn = db_cursor.fetchone()[0]
    assert "priority" in defn and "low" in defn and "critical" in defn

    # FK tickets.project_id → projects.id ON DELETE CASCADE
    db_cursor.execute(
        "SELECT confdeltype FROM pg_constraint WHERE conname = 'tickets_project_id_fkey'"
    )
    assert db_cursor.fetchone()[0] == 'c'  # cascade
```

## Migration drift detection (placeholder)

If a migration tool is introduced later, wire `prisma migrate diff --exit-code` (or equivalent) into CI as a fast pre-flight before heavier tests. Capture a `pg_dump --schema-only` snapshot before and after the migration and diff table-by-table so only intended tables changed.

## Data preservation during migration (placeholder)

To test that a change preserves existing rows: apply schema N-1, insert data, apply the change, assert rows survived. Since this repo uses idempotent `CREATE TABLE IF NOT EXISTS`, the preservation test verifies that re-running schema init does not drop existing data.

## Anti-Patterns

- **Testing against production database copies** — use the dedicated test DB.
- **Using ORM sync instead of the committed schema** — tests must use `sql/schema.sql`, the same mechanism as CI.
