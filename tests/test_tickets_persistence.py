"""Persistence (integration) tests for tickets — Slice B (PS-11).

Tests drive the API over HTTP with ``requests`` against a running server and
verify persistence directly in PostgreSQL with ``psycopg``. Each test seeds
its own uniquely named project/ticket and cleans up the rows it creates, so
tests are repeatable and leave no leftover data (no cross-process rollback).

Prerequisites: PostgreSQL up (``DATABASE_URL``) and the FastAPI server
running (``API_BASE_URL``) with the schema initialised — see README and CI.
"""

from __future__ import annotations

from uuid import uuid4

import psycopg
import requests

from conftest import API_BASE_URL, TEST_NAME_PREFIX, count_rows, get_db_connection

PROJECTS_URL = f"{API_BASE_URL}/projects"
TICKETS_URL = f"{API_BASE_URL}/tickets"

# schema.sql CHECK constraint on tickets.status:
# status in ('open', 'in_progress', 'resolved', 'closed')
ALLOWED_STATUSES = ("open", "in_progress", "resolved", "closed")
# Note: sql/schema.sql has no `resolved_at` column on tickets; only
# `created_at` / `updated_at` are tracked. Tests therefore assert `updated_at`
# moves forward on status changes.


def unique_value(kind: str) -> str:
    return f"{TEST_NAME_PREFIX}{kind}-{uuid4()}"


def seed_project(name: str | None = None) -> str:
    """Create a project via POST /projects and return its id as a string."""
    response = requests.post(
        f"{PROJECTS_URL}/",
        json={
            "name": name or unique_value("project"),
            "description": "PS-11 test project",
        },
        timeout=10,
    )
    assert response.status_code == 201, f"project seed failed: {response.text}"
    return response.json()["id"]


def create_ticket(project_id: str, status: str = "open", **fields) -> tuple[str, dict]:
    """Create a ticket via POST /tickets and return (id, response body)."""
    payload = {
        "project_id": project_id,
        "title": unique_value("ticket"),
        "status": status,
        "priority": "high",
        "description": "PS-11 persistence test ticket",
    }
    payload.update(fields)
    response = requests.post(f"{TICKETS_URL}/", json=payload, timeout=10)
    assert response.status_code == 201, f"ticket create failed: {response.text}"
    return response.json()["id"], response.json()


def fetch_ticket(db_cursor: psycopg.Cursor, ticket_id: str) -> dict | None:
    """Return a ticket row from PostgreSQL as a dict, or None if missing."""
    db_cursor.execute(
        """
        SELECT id, project_id, title, status, priority, description, created_at, updated_at
        FROM tickets
        WHERE id = %s
        """,
        (ticket_id,),
    )
    row = db_cursor.fetchone()
    if row is None:
        return None
    return {
        "id": str(row[0]),
        "project_id": str(row[1]),
        "title": row[2],
        "status": row[3],
        "priority": row[4],
        "description": row[5],
        "created_at": row[6],
        "updated_at": row[7],
    }


def test_create_ticket_persisted_in_db(db_conn, db_cursor, cleanup_tracker):
    """POST /tickets (201) -> row persisted with expected columns/values."""
    project_id = seed_project()
    cleanup_tracker("projects", [project_id])

    ticket_id, body = create_ticket(
        project_id, status="open", priority="high", description="PS-11 create ticket"
    )
    cleanup_tracker("tickets", [ticket_id])

    # HTTP response body shape
    assert body["id"] == ticket_id
    assert body["project_id"] == project_id
    assert body["status"] == "open"
    assert body["priority"] == "high"
    assert body["title"].startswith(TEST_NAME_PREFIX)
    assert body["description"] == "PS-11 create ticket"
    assert body["created_at"] and body["updated_at"]

    # Direct SELECT: the same row/values are actually persisted in PostgreSQL
    row = fetch_ticket(db_cursor, ticket_id)
    assert row is not None
    assert row["project_id"] == project_id
    assert row["title"] == body["title"]
    assert row["status"] == "open"
    assert row["priority"] == "high"
    assert row["description"] == "PS-11 create ticket"
    assert row["created_at"] is not None
    assert row["updated_at"] is not None

    # Parent project row exists and is intact
    db_cursor.execute("SELECT id FROM projects WHERE id = %s", (project_id,))
    assert db_cursor.fetchone() is not None


def test_ticket_status_transitions_and_timestamps(db_conn, db_cursor, cleanup_tracker):
    """PATCH /tickets/{id} across open -> in_progress -> resolved; DB verified."""
    project_id = seed_project()
    cleanup_tracker("projects", [project_id])

    ticket_id, _ = create_ticket(project_id, status="open")
    cleanup_tracker("tickets", [ticket_id])

    def status_and_updated_at() -> tuple[str, object]:
        row = fetch_ticket(db_cursor, ticket_id)
        assert row is not None, "ticket disappeared from DB"
        return row["status"], row["updated_at"]

    status, updated_at_open = status_and_updated_at()
    assert status == "open"

    # open -> in_progress
    response = requests.patch(
        f"{TICKETS_URL}/{ticket_id}", json={"status": "in_progress"}, timeout=10
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "in_progress"
    status, updated_at_in_progress = status_and_updated_at()
    assert status == "in_progress"
    assert updated_at_in_progress >= updated_at_open

    # in_progress -> resolved
    response = requests.patch(
        f"{TICKETS_URL}/{ticket_id}", json={"status": "resolved"}, timeout=10
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "resolved"
    status, updated_at_resolved = status_and_updated_at()
    assert status == "resolved"
    assert updated_at_resolved >= updated_at_in_progress

    # No `resolved_at` column exists in the current schema; `updated_at` is the
    # timestamp field the router maintains on every update.


def test_delete_ticket_removes_row_project_stays_intact(db_conn, db_cursor, cleanup_tracker):
    """DELETE /tickets/{id} (204): ticket gone, project intact, comments cascaded."""
    project_id = seed_project()
    cleanup_tracker("projects", [project_id])

    ticket_id, _ = create_ticket(project_id)
    cleanup_tracker("tickets", [ticket_id])

    # Insert a comment directly in PostgreSQL to exercise ON DELETE CASCADE.
    db_cursor.execute(
        """
        INSERT INTO comments (ticket_id, author, content)
        VALUES (%s, %s, %s)
        RETURNING id
        """,
        (ticket_id, "qa-bot", f"{TEST_NAME_PREFIX}comment"),
    )
    comment_id = str(db_cursor.fetchone()[0])
    cleanup_tracker("comments", [comment_id])

    response = requests.delete(f"{TICKETS_URL}/{ticket_id}", timeout=10)
    assert response.status_code == 204, response.text

    # Ticket removed from the DB
    assert fetch_ticket(db_cursor, ticket_id) is None

    # Parent project remains intact
    db_cursor.execute("SELECT id FROM projects WHERE id = %s", (project_id,))
    assert db_cursor.fetchone() is not None

    # Comment cascaded away with the ticket
    db_cursor.execute("SELECT id FROM comments WHERE id = %s", (comment_id,))
    assert db_cursor.fetchone() is None


def test_rejected_operations_leave_row_counts_unchanged(db_conn, cleanup_tracker):
    """422/404/failed operations must not insert or delete any rows."""
    project_id = seed_project()
    cleanup_tracker("projects", [project_id])

    projects_before = count_rows(get_db_connection(), "projects")
    tickets_before = count_rows(get_db_connection(), "tickets")
    nonexistent = str(uuid4())

    # --- invalid payloads -> 422 ---
    response = requests.post(
        f"{TICKETS_URL}/", json={"project_id": project_id}, timeout=10
    )
    assert response.status_code == 422, response.text  # missing required 'title'

    response = requests.post(
        f"{TICKETS_URL}/",
        json={"project_id": "not-a-uuid", "title": "x"},
        timeout=10,
    )
    assert response.status_code == 422, response.text  # project_id not a UUID

    response = requests.post(
        f"{TICKETS_URL}/",
        json={"project_id": project_id, "title": "x", "status": 123},
        timeout=10,
    )
    assert response.status_code == 422, response.text  # status not a string

    # --- nonexistent ticket -> 404 ---
    response = requests.patch(
        f"{TICKETS_URL}/{nonexistent}", json={"status": "resolved"}, timeout=10
    )
    assert response.status_code == 404, response.text
    response = requests.delete(f"{TICKETS_URL}/{nonexistent}", timeout=10)
    assert response.status_code == 404, response.text

    # --- nonexistent project -> 404 (lookup) / rejected (ticket create) ---
    response = requests.get(f"{PROJECTS_URL}/{nonexistent}", timeout=10)
    assert response.status_code == 404, response.text

    response = requests.post(
        f"{TICKETS_URL}/",
        json={"project_id": nonexistent, "title": "x"},
        timeout=10,
    )
    assert response.status_code == 409, response.text  # DB FK violation mapped to 409

    # --- status string outside the DB CHECK constraint -> rejected ---
    response = requests.post(
        f"{TICKETS_URL}/",
        json={"project_id": project_id, "title": "x", "status": "not-a-status"},
        timeout=10,
    )
    assert response.status_code == 422, response.text  # DB CHECK violation mapped to 422

    # Row counts unchanged after all rejected / failed operations
    assert count_rows(get_db_connection(), "projects") == projects_before
    assert count_rows(get_db_connection(), "tickets") == tickets_before


def test_get_ticket_by_id(db_conn, db_cursor, cleanup_tracker):
    """TC-DB-024: GET /tickets/{id} → 200 for existing, 404 for nonexistent."""
    project_id = seed_project()
    cleanup_tracker("projects", [project_id])

    ticket_id, body = create_ticket(project_id, status="open", priority="high")
    cleanup_tracker("tickets", [ticket_id])

    # GET existing ticket → 200 with matching body
    response = requests.get(f"{TICKETS_URL}/{ticket_id}", timeout=10)
    assert response.status_code == 200, response.text
    got = response.json()
    assert got["id"] == ticket_id
    assert got["project_id"] == project_id
    assert got["title"] == body["title"]
    assert got["status"] == body["status"]
    assert got["priority"] == body["priority"]
    assert got["description"] == body["description"]

    # GET nonexistent ticket → 404
    nonexistent = str(uuid4())
    response = requests.get(f"{TICKETS_URL}/{nonexistent}", timeout=10)
    assert response.status_code == 404, response.text


def test_whitespace_only_strings_rejected_by_api(db_conn, cleanup_tracker):
    """TC-DB-025: whitespace-only strings rejected with HTTP 422; row counts unchanged."""
    project_id = seed_project()
    cleanup_tracker("projects", [project_id])

    projects_before = count_rows(get_db_connection(), "projects")

    # Whitespace-only project name -> 422
    response = requests.post(
        f"{PROJECTS_URL}/", json={"name": "   "}, timeout=10
    )
    assert response.status_code == 422, response.text

    # Whitespace-only ticket title -> 422
    response = requests.post(
        f"{TICKETS_URL}/",
        json={"project_id": project_id, "title": "   "},
        timeout=10,
    )
    assert response.status_code == 422, response.text

    # Seed a valid ticket to patch
    ticket_id, _ = create_ticket(project_id)
    cleanup_tracker("tickets", [ticket_id])

    # Baseline row counts after the intentional valid ticket
    tickets_before = count_rows(get_db_connection(), "tickets")

    # Whitespace-only title on PATCH -> 422
    response = requests.patch(
        f"{TICKETS_URL}/{ticket_id}", json={"title": "   "}, timeout=10
    )
    assert response.status_code == 422, response.text

    # Whitespace-only description on PATCH -> 422
    response = requests.patch(
        f"{TICKETS_URL}/{ticket_id}", json={"description": "   "}, timeout=10
    )
    assert response.status_code == 422, response.text

    # Row counts unchanged after all rejections
    assert count_rows(get_db_connection(), "projects") == projects_before
    assert count_rows(get_db_connection(), "tickets") == tickets_before


