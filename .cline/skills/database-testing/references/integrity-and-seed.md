# Integrity & Seed — Database Testing (PostgreSQL 16 + psycopg)

## Constraint rejection tests

Assert that each constraint rejects invalid data at the `psycopg` pool level — not at the application-validation layer, which can mask a missing DB constraint. Expect the specific `psycopg` error and assert no dirty row remains.

```python
import psycopg
from conftest import get_db_connection

def test_status_check_constraint_rejects_invalid(db_conn, db_cursor, cleanup_tracker):
    project_id = seed_project_via_api()
    cleanup_tracker("projects", [project_id])

    invalid_id = str(uuid4())
    with pytest.raises(psycopg.errors.CheckViolation):
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO tickets (id, project_id, title, status, priority, description) "
                    "VALUES (%s, %s, %s, %s, %s, %s)",
                    (invalid_id, project_id, "bad-status", "not-a-status", "low", "should fail"),
                )
            conn.commit()

    db_cursor.execute("SELECT id FROM tickets WHERE id = %s", (invalid_id,))
    assert db_cursor.fetchone() is None
```

Repeat for:
- `NOT NULL` on `tickets.project_id`, `tickets.title`, `comments.author`, `comments.content` → `psycopg.errors.NotNullViolation`
- `CHECK` on `status` → `CheckViolation` (invalid status)
- `CHECK` on `priority` → `CheckViolation` (invalid priority)
- `FOREIGN KEY` `tickets.project_id → projects.id` → `ForeignKeyViolation` (non-existent project_id)
- `FOREIGN KEY` `comments.ticket_id → tickets.id` → `ForeignKeyViolation` (non-existent ticket_id)

## Orphan checks (referential integrity)

Run anti-join queries to assert no orphan records:

```python
# No tickets without a project
db_cursor.execute(
    "SELECT t.id FROM tickets t "
    "LEFT JOIN projects p ON t.project_id = p.id "
    "WHERE p.id IS NULL AND t.title LIKE %s",
    (f"{PS12_PREFIX}%",),
)
assert db_cursor.fetchall() == []

# No comments without a ticket
db_cursor.execute(
    "SELECT c.id FROM comments c "
    "LEFT JOIN tickets t ON c.ticket_id = t.id "
    "WHERE t.id IS NULL AND c.content LIKE %s",
    (f"{PS12_PREFIX}%",),
)
assert db_cursor.fetchall() == []
```

Also check the entire table (not just prefixed rows) to catch pre-existing corruption.

## Duplicate checks

```python
# No duplicate primary keys
db_cursor.execute(
    "SELECT id, COUNT(*) as cnt FROM tickets WHERE title LIKE %s "
    "GROUP BY id HAVING COUNT(*) > 1",
    (f"{PS12_PREFIX}%",),
)
assert db_cursor.fetchall() == []

# No duplicate project names among test rows (business rule, not DB constraint)
db_cursor.execute(
    "SELECT name, COUNT(*) as cnt FROM projects WHERE name LIKE %s "
    "GROUP BY name HAVING COUNT(*) > 1",
    (f"{PS12_PREFIX}%",),
)
assert db_cursor.fetchall() == []
```

## Cascade delete

```python
# ON DELETE CASCADE from tickets → comments
with get_db_connection() as conn:
    with conn.cursor() as cur:
        cur.execute("DELETE FROM tickets WHERE id = %s", (ticket_id,))
    conn.commit()

db_cursor.execute("SELECT id FROM comments WHERE id = %s", (comment_id,))
assert db_cursor.fetchone() is None  # cascaded away
```

## Deterministic seed data

Build records from deterministic generators:

```python
def unique_value(kind: str) -> str:
    return f"{prefix}{kind}-{uuid4()}"  # unique but identifiable by prefix
```

Use fixed timestamps (`2026-01-01T00:00:00Z`, never `datetime.now()` with no argument) so tests are repeatable. Never use `uuid()` alone in assertions — always pair with the test prefix so rows can be swept.

## Cleanup helpers

```python
def cleanup_by_ids(conn, table, ids):
    if not ids:
        return
    with conn.cursor() as cur:
        for row_id in ids:
            cur.execute(f"DELETE FROM {table} WHERE id = %s", (str(row_id),))

def cleanup_by_prefix(conn, table, column, prefix):
    with conn.cursor() as cur:
        cur.execute(f"DELETE FROM {table} WHERE {column} LIKE %s", (f"{prefix}%",))
        return cur.rowcount

def sweep_leftover_rows(conn, prefix="ps11-test-"):
    cleanup_by_prefix(conn, "comments", "content", prefix)
    cleanup_by_prefix(conn, "tickets", "title", prefix)
    cleanup_by_prefix(conn, "projects", "name", prefix)
```

`cleanup_tracker` fixture registers `(table, ids)` during a test and deletes them on teardown (reversed order), even when the test fails. A session-scoped `sweep_test_rows_after_session` runs a safety sweep at the end.

## Anti-Patterns

- **Testing against production database copies** — PII, non-deterministic, changes unpredictably; use synthetic seed data.
- **Shared database state between tests** — use deterministic cleanup after every test.
- **Ignoring constraint verification** — constraints are only useful if tests prove they reject invalid data.
- **Seeding with random data** — `uuid()` and `now()` produce different data every run; use fixed seeds and fixed values.
