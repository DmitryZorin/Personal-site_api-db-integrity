"""SQL data integrity checks against PostgreSQL — Slice C (PS-12).

Tests verify database-level integrity constraints and consistency:
- Orphan checks using LEFT JOIN ... IS NULL
- Duplicate checks using GROUP BY ... HAVING COUNT(*) > 1
- Constraint & blank/null validation (CHECK, NOT NULL, non-empty)
- Aggregate consistency (DB counts vs API responses / seeded counts)

All test rows use the ``ps12-test-`` prefix and are deterministically cleaned up
via fixtures from ``conftest.py``.
"""

from __future__ import annotations

from uuid import uuid4

import psycopg
import pytest
import requests

from conftest import (
    API_BASE_URL,
    TEST_NAME_PREFIX,
    cleanup_by_ids,
    cleanup_by_prefix,
    count_rows,
    get_db_connection,
)

# Use a distinct prefix for Slice C tests to avoid any collision with Slice B
PS12_PREFIX = "ps12-test-"

PROJECTS_URL = f"{API_BASE_URL}/projects"
TICKETS_URL = f"{API_BASE_URL}/tickets"

# Valid enum values from schema.sql CHECK constraints
VALID_STATUSES = ("open", "in_progress", "resolved", "closed")
VALID_PRIORITIES = ("low", "medium", "high", "critical")


def unique_value(kind: str) -> str:
    """Generate a unique test value with the PS-12 prefix for text columns (name, title, etc.)."""
    return f"{PS12_PREFIX}{kind}-{uuid4()}"


def unique_uuid() -> str:
    """Generate a proper UUID string for ID columns."""
    return str(uuid4())


def seed_project_via_api(name: str | None = None, description: str | None = None) -> str:
    """Create a project via POST /projects and return its id as a string."""
    payload = {
        "name": name or unique_value("project"),
        "description": description or "PS-12 integrity test project",
    }
    response = requests.post(f"{PROJECTS_URL}/", json=payload, timeout=10)
    assert response.status_code == 201, f"project seed failed: {response.text}"
    return response.json()["id"]


def seed_ticket_via_api(project_id: str, **overrides) -> tuple[str, dict]:
    """Create a ticket via POST /tickets and return (id, response body)."""
    payload = {
        "project_id": project_id,
        "title": unique_value("ticket"),
        "status": "open",
        "priority": "medium",
        "description": "PS-12 integrity test ticket",
    }
    payload.update(overrides)
    response = requests.post(f"{TICKETS_URL}/", json=payload, timeout=10)
    assert response.status_code == 201, f"ticket create failed: {response.text}"
    return response.json()["id"], response.json()


def seed_comment_via_sql(db_cursor: psycopg.Cursor, ticket_id: str, author: str | None = None, content: str | None = None) -> str:
    """Insert a comment directly via SQL and return its id."""
    db_cursor.execute(
        """
        INSERT INTO comments (ticket_id, author, content)
        VALUES (%s, %s, %s)
        RETURNING id
        """,
        (ticket_id, author or unique_value("author"), content or unique_value("comment")),
    )
    return str(db_cursor.fetchone()[0])


# ---------------------------------------------------------------------------
# 1. Orphan checks (LEFT JOIN ... IS NULL)
# ---------------------------------------------------------------------------


def test_no_orphan_tickets_without_project(db_conn, db_cursor, cleanup_tracker):
    """Verify no tickets exist whose project_id does not reference a projects row.

    The FK constraint on tickets.project_id -> projects.id prevents orphans at the DB level.
    This test verifies:
    1. Direct SQL INSERT with invalid project_id raises ForeignKeyViolation
    2. LEFT JOIN check finds no orphans in existing data
    """
    # Seed valid data via API
    project_id = seed_project_via_api()
    cleanup_tracker("projects", [project_id])

    ticket_id, _ = seed_ticket_via_api(project_id)
    cleanup_tracker("tickets", [ticket_id])

    # Verify FK constraint prevents orphan creation
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO tickets (id, project_id, title, status, priority, description)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (
                        unique_uuid(),
                        str(uuid4()),  # non-existent project_id
                        unique_value("orphan-title"),
                        "open",
                        "low",
                        "orphan ticket",
                    ),
                )
            conn.commit()

    # Orphan check: LEFT JOIN tickets -> projects WHERE projects.id IS NULL
    # Should find no orphans among our test data
    db_cursor.execute(
        """
        SELECT t.id
        FROM tickets t
        LEFT JOIN projects p ON t.project_id = p.id
        WHERE p.id IS NULL
          AND t.title LIKE %s
        """,
        (f"{PS12_PREFIX}%",),
    )
    orphans = db_cursor.fetchall()
    assert orphans == [], "No orphan tickets should exist (FK constraint prevents them)"

    # Also verify no orphans exist in the entire table (not just our prefix)
    db_cursor.execute(
        """
        SELECT COUNT(*)
        FROM tickets t
        LEFT JOIN projects p ON t.project_id = p.id
        WHERE p.id IS NULL
        """
    )
    assert db_cursor.fetchone()[0] == 0, "No orphan tickets should exist in entire table"


def test_no_orphan_comments_without_ticket(db_conn, db_cursor, cleanup_tracker):
    """Verify no comments exist whose ticket_id does not reference a tickets row.

    The FK constraint on comments.ticket_id -> tickets.id prevents orphans at the DB level.
    This test verifies:
    1. Direct SQL INSERT with invalid ticket_id raises ForeignKeyViolation
    2. LEFT JOIN check finds no orphans in existing data
    """
    project_id = seed_project_via_api()
    cleanup_tracker("projects", [project_id])

    ticket_id, _ = seed_ticket_via_api(project_id)
    cleanup_tracker("tickets", [ticket_id])

    # Valid comment via SQL
    valid_comment_id = seed_comment_via_sql(db_cursor, ticket_id)
    cleanup_tracker("comments", [valid_comment_id])

    # Verify FK constraint prevents orphan creation
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO comments (id, ticket_id, author, content)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (
                        unique_uuid(),
                        str(uuid4()),  # non-existent ticket_id
                        unique_value("orphan-author"),
                        "orphan comment",
                    ),
                )
            conn.commit()

    # Orphan check: LEFT JOIN comments -> tickets WHERE tickets.id IS NULL
    # Should find no orphans among our test data
    db_cursor.execute(
        """
        SELECT c.id
        FROM comments c
        LEFT JOIN tickets t ON c.ticket_id = t.id
        WHERE t.id IS NULL
          AND c.content LIKE %s
        """,
        (f"{PS12_PREFIX}%",),
    )
    orphans = db_cursor.fetchall()
    assert orphans == [], "No orphan comments should exist (FK constraint prevents them)"

    # Also verify no orphans exist in the entire table (not just our prefix)
    db_cursor.execute(
        """
        SELECT COUNT(*)
        FROM comments c
        LEFT JOIN tickets t ON c.ticket_id = t.id
        WHERE t.id IS NULL
        """
    )
    assert db_cursor.fetchone()[0] == 0, "No orphan comments should exist in entire table"


# ---------------------------------------------------------------------------
# 2. Duplicate checks (GROUP BY ... HAVING COUNT(*) > 1)
# ---------------------------------------------------------------------------


def test_no_duplicate_primary_keys(db_conn, db_cursor, cleanup_tracker):
    """Primary keys (id columns) must be unique across all three tables."""
    project_id = seed_project_via_api()
    cleanup_tracker("projects", [project_id])

    ticket_id, _ = seed_ticket_via_api(project_id)
    cleanup_tracker("tickets", [ticket_id])

    comment_id = seed_comment_via_sql(db_cursor, ticket_id)
    cleanup_tracker("comments", [comment_id])

    # Check projects.id uniqueness
    db_cursor.execute(
        """
        SELECT id, COUNT(*) as cnt
        FROM projects
        WHERE name LIKE %s
        GROUP BY id
        HAVING COUNT(*) > 1
        """,
        (f"{PS12_PREFIX}%",),
    )
    assert db_cursor.fetchall() == [], "Duplicate project IDs found"

    # Check tickets.id uniqueness
    db_cursor.execute(
        """
        SELECT id, COUNT(*) as cnt
        FROM tickets
        WHERE title LIKE %s
        GROUP BY id
        HAVING COUNT(*) > 1
        """,
        (f"{PS12_PREFIX}%",),
    )
    assert db_cursor.fetchall() == [], "Duplicate ticket IDs found"

    # Check comments.id uniqueness
    db_cursor.execute(
        """
        SELECT id, COUNT(*) as cnt
        FROM comments
        WHERE content LIKE %s
        GROUP BY id
        HAVING COUNT(*) > 1
        """,
        (f"{PS12_PREFIX}%",),
    )
    assert db_cursor.fetchall() == [], "Duplicate comment IDs found"


def test_no_duplicate_project_names_among_test_rows(db_cursor, cleanup_tracker):
    """Project names should be unique among our test rows (business rule, not DB constraint).

    The schema does not enforce UNIQUE on projects.name, but our test data
    generator uses UUIDs so duplicates are extremely unlikely. This test
    documents the expectation and would catch a regression if the generator
    changed.
    """
    # Seed multiple projects with unique names (reduced for speed)
    ids = []
    for _ in range(3):
        pid = seed_project_via_api()
        ids.append(pid)
    cleanup_tracker("projects", ids)

    db_cursor.execute(
        """
        SELECT name, COUNT(*) as cnt
        FROM projects
        WHERE name LIKE %s
        GROUP BY name
        HAVING COUNT(*) > 1
        """,
        (f"{PS12_PREFIX}%",),
    )
    duplicates = db_cursor.fetchall()
    assert duplicates == [], f"Duplicate project names found among test rows: {duplicates}"


def test_no_duplicate_ticket_titles_per_project_among_test_rows(db_cursor, cleanup_tracker):
    """Ticket titles should be unique per project among our test rows.

    The schema does not enforce this, but our generator uses UUIDs.
    """
    project_id = seed_project_via_api()
    cleanup_tracker("projects", [project_id])

    ticket_ids = []
    for _ in range(3):
        tid, _ = seed_ticket_via_api(project_id)
        ticket_ids.append(tid)
    cleanup_tracker("tickets", ticket_ids)

    db_cursor.execute(
        """
        SELECT project_id, title, COUNT(*) as cnt
        FROM tickets
        WHERE title LIKE %s
        GROUP BY project_id, title
        HAVING COUNT(*) > 1
        """,
        (f"{PS12_PREFIX}%",),
    )
    duplicates = db_cursor.fetchall()
    assert duplicates == [], f"Duplicate (project_id, title) pairs found: {duplicates}"


# ---------------------------------------------------------------------------
# 3. Constraint & blank/null validation checks
# ---------------------------------------------------------------------------


def test_status_check_constraint_rejects_invalid_values(db_conn, db_cursor, cleanup_tracker):
    """Direct SQL INSERT with invalid status must raise CHECK constraint violation."""
    project_id = seed_project_via_api()
    cleanup_tracker("projects", [project_id])

    invalid_ticket_id = unique_uuid()

    with pytest.raises(psycopg.errors.CheckViolation):
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO tickets (id, project_id, title, status, priority, description)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (
                        invalid_ticket_id,
                        project_id,
                        unique_value("bad-status-title"),
                        "not-a-valid-status",  # violates CHECK constraint
                        "low",
                        "should fail",
                    ),
                )
            conn.commit()

    # Verify the row was NOT inserted (constraint violation rolls back)
    db_cursor.execute("SELECT id FROM tickets WHERE id = %s", (invalid_ticket_id,))
    assert db_cursor.fetchone() is None, "Invalid status row must not persist after CHECK violation"


def test_priority_check_constraint_rejects_invalid_values(db_conn, db_cursor, cleanup_tracker):
    """Direct SQL INSERT with invalid priority must raise CHECK constraint violation."""
    project_id = seed_project_via_api()
    cleanup_tracker("projects", [project_id])

    invalid_ticket_id = unique_uuid()

    with pytest.raises(psycopg.errors.CheckViolation):
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO tickets (id, project_id, title, status, priority, description)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (
                        invalid_ticket_id,
                        project_id,
                        unique_value("bad-priority-title"),
                        "open",
                        "not-a-valid-priority",  # violates CHECK constraint
                        "should fail",
                    ),
                )
            conn.commit()

    db_cursor.execute("SELECT id FROM tickets WHERE id = %s", (invalid_ticket_id,))
    assert db_cursor.fetchone() is None, "Invalid priority row must not persist after CHECK violation"


def test_not_null_constraints_on_required_columns(db_conn, db_cursor, cleanup_tracker):
    """Direct SQL INSERT with NULL in NOT NULL columns must raise NOT NULL violation."""
    project_id = seed_project_via_api()
    cleanup_tracker("projects", [project_id])

    # Test NOT NULL on tickets.project_id
    with pytest.raises(psycopg.errors.NotNullViolation):
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO tickets (id, title, status, priority, description)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (
                        unique_uuid(),
                        unique_value("null-proj-title"),
                        "open",
                        "low",
                        "missing project_id",
                    ),
                )
            conn.commit()

    # Test NOT NULL on tickets.title
    with pytest.raises(psycopg.errors.NotNullViolation):
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO tickets (id, project_id, status, priority, description)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (
                        unique_uuid(),
                        project_id,
                        "open",
                        "low",
                        "missing title",
                    ),
                )
            conn.commit()

    # Test NOT NULL on comments.author
    ticket_id, _ = seed_ticket_via_api(project_id)
    cleanup_tracker("tickets", [ticket_id])

    with pytest.raises(psycopg.errors.NotNullViolation):
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO comments (id, ticket_id, content)
                    VALUES (%s, %s, %s)
                    """,
                    (
                        unique_uuid(),
                        ticket_id,
                        "content without author",
                    ),
                )
            conn.commit()

    # Test NOT NULL on comments.content
    with pytest.raises(psycopg.errors.NotNullViolation):
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO comments (id, ticket_id, author)
                    VALUES (%s, %s, %s)
                    """,
                    (
                        unique_uuid(),
                        ticket_id,
                        "author without content",
                    ),
                )
            conn.commit()


def test_non_empty_string_constraints_on_text_columns(db_conn, db_cursor, cleanup_tracker):
    """TC-DB-026: empty / whitespace-only strings rejected by DB CHECK constraint.

    Direct SQL inserts of '' or '   ' into projects.name, tickets.title,
    comments.author, comments.content must raise psycopg.errors.CheckViolation
    and leave no dirty row behind.
    """
    project_id = seed_project_via_api()
    cleanup_tracker("projects", [project_id])

    # projects.name: empty string -> CheckViolation
    bad_project_id = unique_uuid()
    with pytest.raises(psycopg.errors.CheckViolation):
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO projects (id, name, description)
                    VALUES (%s, %s, %s)
                    """,
                    (bad_project_id, "", "blank-name project"),
                )
            conn.commit()
    db_cursor.execute("SELECT id FROM projects WHERE id = %s", (bad_project_id,))
    assert db_cursor.fetchone() is None, "blank project name must not persist"

    # tickets.title: whitespace-only -> CheckViolation
    bad_ticket_id = unique_uuid()
    with pytest.raises(psycopg.errors.CheckViolation):
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO tickets (id, project_id, title, status, priority, description)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (bad_ticket_id, project_id, "   ", "open", "low", "blank-title ticket"),
                )
            conn.commit()
    db_cursor.execute("SELECT id FROM tickets WHERE id = %s", (bad_ticket_id,))
    assert db_cursor.fetchone() is None, "blank ticket title must not persist"

    # Seed a ticket for comment inserts
    ticket_id, _ = seed_ticket_via_api(project_id)
    cleanup_tracker("tickets", [ticket_id])

    # comments.author: whitespace-only -> CheckViolation
    bad_comment_id = unique_uuid()
    with pytest.raises(psycopg.errors.CheckViolation):
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO comments (id, ticket_id, author, content)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (bad_comment_id, ticket_id, "   ", "content with blank author"),
                )
            conn.commit()
    db_cursor.execute("SELECT id FROM comments WHERE id = %s", (bad_comment_id,))
    assert db_cursor.fetchone() is None, "blank comment author must not persist"

    # comments.content: whitespace-only -> CheckViolation
    bad_comment_id2 = unique_uuid()
    with pytest.raises(psycopg.errors.CheckViolation):
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO comments (id, ticket_id, author, content)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (bad_comment_id2, ticket_id, "blank-author", "   "),
                )
            conn.commit()
    db_cursor.execute("SELECT id FROM comments WHERE id = %s", (bad_comment_id2,))
    assert db_cursor.fetchone() is None, "blank comment content must not persist"


def test_fk_constraint_rejects_invalid_project_id_on_ticket_insert(db_conn, db_cursor, cleanup_tracker):
    """Direct SQL INSERT with non-existent project_id must raise FK violation."""
    invalid_ticket_id = unique_uuid()

    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO tickets (id, project_id, title, status, priority, description)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (
                        invalid_ticket_id,
                        str(uuid4()),  # non-existent project_id
                        unique_value("bad-fk-title"),
                        "open",
                        "low",
                        "bad FK test",
                    ),
                )
            conn.commit()

    db_cursor.execute("SELECT id FROM tickets WHERE id = %s", (invalid_ticket_id,))
    assert db_cursor.fetchone() is None, "FK violation must not leave a dirty row"


def test_fk_constraint_rejects_invalid_ticket_id_on_comment_insert(db_conn, db_cursor, cleanup_tracker):
    """Direct SQL INSERT with non-existent ticket_id must raise FK violation."""
    invalid_comment_id = unique_uuid()

    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO comments (id, ticket_id, author, content)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (
                        invalid_comment_id,
                        str(uuid4()),  # non-existent ticket_id
                        unique_value("bad-fk-author"),
                        "bad FK test",
                    ),
                )
            conn.commit()

    db_cursor.execute("SELECT id FROM comments WHERE id = %s", (invalid_comment_id,))
    assert db_cursor.fetchone() is None, "FK violation must not leave a dirty row"


def test_cascade_delete_ticket_removes_comments(db_conn, db_cursor, cleanup_tracker):
    """ON DELETE CASCADE from tickets -> comments works at the DB level."""
    project_id = seed_project_via_api()
    cleanup_tracker("projects", [project_id])

    ticket_id, _ = seed_ticket_via_api(project_id)
    cleanup_tracker("tickets", [ticket_id])

    # Add comments directly via SQL
    comment_ids = []
    for _ in range(3):
        cid = seed_comment_via_sql(db_cursor, ticket_id)
        comment_ids.append(cid)
    cleanup_tracker("comments", comment_ids)

    # Delete ticket directly in DB (simulating CASCADE)
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM tickets WHERE id = %s", (ticket_id,))
        conn.commit()

    # Ticket should be gone
    db_cursor.execute("SELECT id FROM tickets WHERE id = %s", (ticket_id,))
    assert db_cursor.fetchone() is None

    # Comments should be cascaded away
    for cid in comment_ids:
        db_cursor.execute("SELECT id FROM comments WHERE id = %s", (cid,))
        assert db_cursor.fetchone() is None, f"Comment {cid} should have been cascaded"

    # Since we manually deleted, remove from cleanup tracker to avoid double-delete errors
    # (cleanup_tracker will try to delete already-gone rows, which is fine - it's a no-op)


# ---------------------------------------------------------------------------
# 4. Aggregate consistency checks
# ---------------------------------------------------------------------------


def test_ticket_count_matches_api_vs_db(db_conn, db_cursor, cleanup_tracker):
    """COUNT(*) of tickets in DB matches the number we seeded via API."""
    project_id = seed_project_via_api()
    cleanup_tracker("projects", [project_id])

    # Seed known number of tickets via API (reduced for speed)
    expected_count = 3
    ticket_ids = []
    for _ in range(expected_count):
        tid, _ = seed_ticket_via_api(project_id)
        ticket_ids.append(tid)
    cleanup_tracker("tickets", ticket_ids)

    # DB count for our prefixed tickets
    db_cursor.execute(
        "SELECT COUNT(*) FROM tickets WHERE title LIKE %s",
        (f"{PS12_PREFIX}%",),
    )
    db_count = db_cursor.fetchone()[0]
    assert db_count == expected_count, f"DB count {db_count} != expected {expected_count}"

    # Since API doesn't have a GET /tickets/{id} endpoint, we verify consistency
    # by checking that all seeded ticket IDs exist in the DB
    for tid in ticket_ids:
        db_cursor.execute("SELECT id FROM tickets WHERE id = %s", (tid,))
        assert db_cursor.fetchone() is not None, f"Seeded ticket {tid} not found in DB"


def test_status_distribution_matches_seeded_counts(db_conn, db_cursor, cleanup_tracker):
    """GROUP BY status in DB matches the exact counts we seeded via API."""
    project_id = seed_project_via_api()
    cleanup_tracker("projects", [project_id])

    # Seed tickets with specific statuses (reduced counts for speed)
    status_counts = {
        "open": 2,
        "in_progress": 2,
        "resolved": 1,
        "closed": 1,
    }
    ticket_ids = []
    for status, count in status_counts.items():
        for _ in range(count):
            tid, _ = seed_ticket_via_api(project_id, status=status)
            ticket_ids.append(tid)
    cleanup_tracker("tickets", ticket_ids)

    # DB GROUP BY status for our prefixed tickets
    db_cursor.execute(
        """
        SELECT status, COUNT(*) as cnt
        FROM tickets
        WHERE title LIKE %s
        GROUP BY status
        ORDER BY status
        """,
        (f"{PS12_PREFIX}%",),
    )
    db_distribution = {row[0]: row[1] for row in db_cursor.fetchall()}

    assert db_distribution == status_counts, f"DB status distribution {db_distribution} != seeded {status_counts}"


def test_priority_distribution_matches_seeded_counts(db_conn, db_cursor, cleanup_tracker):
    """GROUP BY priority in DB matches the exact counts we seeded via API."""
    project_id = seed_project_via_api()
    cleanup_tracker("projects", [project_id])

    priority_counts = {
        "low": 1,
        "medium": 2,
        "high": 1,
        "critical": 1,
    }
    ticket_ids = []
    for priority, count in priority_counts.items():
        for _ in range(count):
            tid, _ = seed_ticket_via_api(project_id, priority=priority)
            ticket_ids.append(tid)
    cleanup_tracker("tickets", ticket_ids)

    db_cursor.execute(
        """
        SELECT priority, COUNT(*) as cnt
        FROM tickets
        WHERE title LIKE %s
        GROUP BY priority
        ORDER BY priority
        """,
        (f"{PS12_PREFIX}%",),
    )
    db_distribution = {row[0]: row[1] for row in db_cursor.fetchall()}

    assert db_distribution == priority_counts, f"DB priority distribution {db_distribution} != seeded {priority_counts}"


def test_project_ticket_comment_counts_consistency(db_conn, db_cursor, cleanup_tracker):
    """Verify referential integrity counts: each ticket belongs to a project, each comment to a ticket."""
    # Seed 2 projects
    project_ids = []
    for _ in range(2):
        pid = seed_project_via_api()
        project_ids.append(pid)
    cleanup_tracker("projects", project_ids)

    # Seed 2 tickets per project (reduced for speed)
    ticket_ids = []
    for pid in project_ids:
        for _ in range(2):
            tid, _ = seed_ticket_via_api(pid)
            ticket_ids.append(tid)
    cleanup_tracker("tickets", ticket_ids)

    # Seed 2 comments per ticket
    comment_ids = []
    for tid in ticket_ids:
        for _ in range(2):
            cid = seed_comment_via_sql(db_cursor, tid)
            comment_ids.append(cid)
    cleanup_tracker("comments", comment_ids)

    # Verify counts via JOINs
    db_cursor.execute(
        """
        SELECT p.id, COUNT(DISTINCT t.id) as ticket_count, COUNT(DISTINCT c.id) as comment_count
        FROM projects p
        LEFT JOIN tickets t ON t.project_id = p.id AND t.title LIKE %s
        LEFT JOIN comments c ON c.ticket_id = t.id AND c.content LIKE %s
        WHERE p.name LIKE %s
        GROUP BY p.id
        """,
        (f"{PS12_PREFIX}%", f"{PS12_PREFIX}%", f"{PS12_PREFIX}%"),
    )
    rows = db_cursor.fetchall()

    assert len(rows) == 2, "Should have 2 projects"
    for row in rows:
        pid, t_count, c_count = row
        assert t_count == 2, f"Project {pid} should have 2 tickets, got {t_count}"
        assert c_count == 4, f"Project {pid} should have 4 comments (2 tickets * 2), got {c_count}"


def test_row_counts_unchanged_after_rejected_api_operations(db_conn, db_cursor, cleanup_tracker):
    """Failed API operations (422, 404, CHECK violations) must not change row counts."""
    project_id = seed_project_via_api()
    cleanup_tracker("projects", [project_id])

    # Seed a valid ticket to have a baseline
    ticket_id, _ = seed_ticket_via_api(project_id)
    cleanup_tracker("tickets", [ticket_id])

    projects_before = count_rows(get_db_connection(), "projects")
    tickets_before = count_rows(get_db_connection(), "tickets")
    comments_before = count_rows(get_db_connection(), "comments")

    # --- Invalid payloads -> 422 ---
    response = requests.post(
        f"{TICKETS_URL}/", json={"project_id": project_id}, timeout=10
    )  # missing required 'title'
    assert response.status_code == 422, response.text

    response = requests.post(
        f"{TICKETS_URL}/",
        json={"project_id": "not-a-uuid", "title": "x"},
        timeout=10,
    )  # project_id not a UUID
    assert response.status_code == 422, response.text

    # --- Nonexistent resources -> 404 ---
    nonexistent = str(uuid4())
    response = requests.patch(
        f"{TICKETS_URL}/{nonexistent}", json={"status": "resolved"}, timeout=10
    )
    assert response.status_code == 404, response.text

    response = requests.delete(f"{TICKETS_URL}/{nonexistent}", timeout=10)
    assert response.status_code == 404, response.text

    # --- Invalid status/priority via API (should be rejected by Pydantic or DB) ---
    response = requests.post(
        f"{TICKETS_URL}/",
        json={"project_id": project_id, "title": "x", "status": "not-a-status"},
        timeout=10,
    )
    assert response.status_code == 422, response.text  # DB CHECK violation mapped to 422

    response = requests.post(
        f"{TICKETS_URL}/",
        json={"project_id": project_id, "title": "x", "priority": "not-a-priority"},
        timeout=10,
    )
    assert response.status_code == 422, response.text  # DB CHECK violation mapped to 422

    # --- Invalid project FK via API ---
    response = requests.post(
        f"{TICKETS_URL}/",
        json={"project_id": nonexistent, "title": "x"},
        timeout=10,
    )
    assert response.status_code == 409, response.text  # DB FK violation mapped to 409

    # Row counts must be unchanged
    assert count_rows(get_db_connection(), "projects") == projects_before
    assert count_rows(get_db_connection(), "tickets") == tickets_before
    assert count_rows(get_db_connection(), "comments") == comments_before


def test_aggregate_counts_including_non_test_data_are_stable(db_conn, db_cursor):
    """Sanity check: total row counts in DB don't unexpectedly shift during test run.

    This ensures our test prefix filtering is working and we're not accidentally
    counting production/test data from other slices.
    """
    # Get baseline counts for ALL rows (not just our prefix)
    db_cursor.execute("SELECT COUNT(*) FROM projects")
    total_projects = db_cursor.fetchone()[0]
    db_cursor.execute("SELECT COUNT(*) FROM tickets")
    total_tickets = db_cursor.fetchone()[0]
    db_cursor.execute("SELECT COUNT(*) FROM comments")
    total_comments = db_cursor.fetchone()[0]

    # Seed a few PS-12 rows
    project_id = seed_project_via_api()
    ticket_id, _ = seed_ticket_via_api(project_id)
    comment_id = seed_comment_via_sql(db_cursor, ticket_id)

    # Counts should have increased by exactly our additions
    db_cursor.execute("SELECT COUNT(*) FROM projects")
    assert db_cursor.fetchone()[0] == total_projects + 1

    db_cursor.execute("SELECT COUNT(*) FROM tickets")
    assert db_cursor.fetchone()[0] == total_tickets + 1

    db_cursor.execute("SELECT COUNT(*) FROM comments")
    assert db_cursor.fetchone()[0] == total_comments + 1

    # Clean up our test rows
    with get_db_connection() as conn:
        cleanup_by_ids(conn, "comments", [comment_id])
        cleanup_by_ids(conn, "tickets", [ticket_id])
        cleanup_by_ids(conn, "projects", [project_id])

    # Back to baseline
    db_cursor.execute("SELECT COUNT(*) FROM projects")
    assert db_cursor.fetchone()[0] == total_projects
    db_cursor.execute("SELECT COUNT(*) FROM tickets")
    assert db_cursor.fetchone()[0] == total_tickets
    db_cursor.execute("SELECT COUNT(*) FROM comments")
    assert db_cursor.fetchone()[0] == total_comments


# ---------------------------------------------------------------------------
# Cleanup verification
# ---------------------------------------------------------------------------


def test_no_ps12_rows_remain_after_test_session(db_conn, db_cursor):
    """Final sanity check: no PS-12 prefixed rows should remain after all tests.

    This runs last (by name ordering) and verifies the cleanup fixtures work.
    """
    for table, column in [
        ("projects", "name"),
        ("tickets", "title"),
        ("comments", "content"),
    ]:
        db_cursor.execute(
            f"SELECT COUNT(*) FROM {table} WHERE {column} LIKE %s",
            (f"{PS12_PREFIX}%",),
        )
        count = db_cursor.fetchone()[0]
        assert count == 0, f"Found {count} leftover PS-12 rows in {table}.{column}"