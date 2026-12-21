# Test Cases: Personal-site API / DB Integrity

**Project:** Dmitry Zorin — QA Engineer Portfolio (API + DB Integrity companion)  
**Repository:** https://github.com/DmitryZorin/Personal-site_api-db-integrity  
**Test Framework:** pytest + requests + psycopg[binary]  
**Version:** 1.0  
**Date:** 2026-12-21  
**Author:** Dmitry Zorin

---

## Test Case Traceability Matrix

| Test Case ID | Title | Priority | Spec File | Status |
|---|---|---|---|---|
| TC-DB-001 | Ticket created via API is persisted in DB | P0 | `test_tickets_persistence.py` | Done |
| TC-DB-002 | Ticket status transitions update `updated_at` | P1 | `test_tickets_persistence.py` | Done |
| TC-DB-003 | Ticket delete cascades; project stays intact | P1 | `test_tickets_persistence.py` | Done |
| TC-DB-004 | Rejected API operations leave row counts unchanged | P2 | `test_tickets_persistence.py` | Done |
| TC-DB-005 | No orphan tickets (FK constraint enforced) | P0 | `test_integrity_checks.py` | Done |
| TC-DB-006 | No orphan comments (FK constraint enforced) | P0 | `test_integrity_checks.py` | Done |
| TC-DB-007 | No duplicate primary keys across all tables | P1 | `test_integrity_checks.py` | Done |
| TC-DB-008 | No duplicate project names among test rows | P2 | `test_integrity_checks.py` | Done |
| TC-DB-009 | No duplicate ticket titles per project | P2 | `test_integrity_checks.py` | Done |
| TC-DB-010 | Status CHECK constraint rejects invalid values | P0 | `test_integrity_checks.py` | Done |
| TC-DB-011 | Priority CHECK constraint rejects invalid values | P0 | `test_integrity_checks.py` | Done |
| TC-DB-012 | NOT NULL constraints on required columns enforced | P0 | `test_integrity_checks.py` | Done |
| TC-DB-013 | Non-empty / whitespace-only string constraints enforced (DB + API) | P2 | `test_integrity_checks.py` | Done (updated for PS-21) |
| TC-DB-014 | FK constraint rejects invalid project_id on ticket | P0 | `test_integrity_checks.py` | Done |
| TC-DB-015 | FK constraint rejects invalid ticket_id on comment | P0 | `test_integrity_checks.py` | Done |
| TC-DB-016 | Cascade delete removes comments | P0 | `test_integrity_checks.py` | Done |
| TC-DB-017 | Ticket count matches API vs DB | P1 | `test_integrity_checks.py` | Done |
| TC-DB-018 | Status distribution matches seeded counts | P1 | `test_integrity_checks.py` | Done |
| TC-DB-019 | Priority distribution matches seeded counts | P1 | `test_integrity_checks.py` | Done |
| TC-DB-020 | Project / ticket / comment counts consistency | P1 | `test_integrity_checks.py` | Done |
| TC-DB-021 | Row counts unchanged after rejected API operations | P2 | `test_integrity_checks.py` | Done |
| TC-DB-022 | Aggregate counts stable (prefix filtering works) | P2 | `test_integrity_checks.py` | Done |
| TC-DB-023 | No PS-12 rows remain after test session | P2 | `test_integrity_checks.py` | Done |
| TC-DB-024 | GET /tickets/{id} returns 200 / 404 | P1 | `test_tickets_persistence.py` | Done |
| TC-DB-025 | Whitespace-only strings rejected at API layer (HTTP 422) | P2 | `test_tickets_persistence.py` | Done (PS-21) |
| TC-DB-026 | Whitespace-only / empty strings rejected by DB CHECK constraint | P2 | `test_integrity_checks.py` | Done (PS-21) |

**Coverage mapping:** 100% of tests in `tests/test_tickets_persistence.py` (PS-11) and `tests/test_integrity_checks.py` (PS-12) are traced above. `conftest.py` fixtures are infrastructure, not behavior tests, and are excluded from the matrix.

**Priority key:** P0 blocks CI/CD merge; P1 blocks merge (warning threshold configurable); P2 advisory, logged for manual review.

## TC-DB-001: Ticket Created via API is Persisted in DB

**Priority:** P0  
**Slice:** PS-11 (`test_tickets_persistence.py`)  
**Test function:** `test_create_ticket_persisted_in_db`

**Steps:**
1. Seed a project via `POST /projects`.
2. Create a ticket via `POST /tickets` (status `open`, priority `high`).
3. Assert HTTP response body: `id`, `project_id`, `status`, `priority`, `title`, `description`, `created_at`, `updated_at`.
4. Direct `SELECT` from PostgreSQL (`tickets` table) for the same `id`; assert all values match.
5. Assert parent `projects` row exists and is intact.

**Expected:**
- HTTP 201 on ticket create.
- DB row exists with identical values (rows persisted, not just HTTP-acknowledged).
- Uses `cleanup_tracker` fixture for deterministic cleanup.

## TC-DB-002: Ticket Status Transitions Update `updated_at`

**Priority:** P1  
**Slice:** PS-11 (`test_tickets_persistence.py`)  
**Test function:** `test_ticket_status_transitions_and_timestamps`

**Steps:**
1. Seed a project and create an `open` ticket via API.
2. Read ticket row from DB (`status`, `updated_at`).
3. `PATCH /tickets/{id}` status → `in_progress`; assert HTTP 200 and DB `status` = `in_progress`, `updated_at` advances.
4. `PATCH /tickets/{id}` status → `resolved`; assert HTTP 200 and DB `status` = `resolved`, `updated_at` advances.

**Expected:**
- Status transitions persist correctly across hops.
- `updated_at` advances (monotonic non-decreasing) on each update.
- No `resolved_at` column exists in current schema; `updated_at` is the timestamp field maintained.

## TC-DB-003: Ticket Delete Cascades; Project Stays Intact

**Priority:** P1  
**Slice:** PS-11 (`test_tickets_persistence.py`)  
**Test function:** `test_delete_ticket_removes_row_project_stays_intact`

**Steps:**
1. Seed a project and create a ticket via API.
2. Insert a comment directly into PostgreSQL (exercises `ON DELETE CASCADE` from `tickets` → `comments`).
3. `DELETE /tickets/{id}`; assert HTTP 204.
4. Assert ticket row is gone from DB (`SELECT ... WHERE id` returns None).
5. Assert parent project row still exists.
6. Assert comment row cascaded away (gone from DB).

**Expected:**
- Ticket removed, project intact, comments cascaded.

## TC-DB-004: Rejected API Operations Leave Row Counts Unchanged

**Priority:** P2  
**Slice:** PS-11 (`test_tickets_persistence.py`)  
**Test function:** `test_rejected_operations_leave_row_counts_unchanged`

**Steps:**
1. Seed a project; capture baseline row counts for `projects` and `tickets`.
2. Submit invalid payloads (missing `title` → 422; non-UUID `project_id` → 422; non-string `status` → 422).
3. Submit requests against nonexistent tickets/projects → 404 / rejected.
4. Submit ticket with invalid status enum → **422** (DB CHECK mapped); invalid project FK → **409** (DB FK mapped).
5. Assert row counts for `projects` and `tickets` unchanged after all rejected operations.

**Expected:**
- No rows inserted or deleted by rejected/failed API operations.

## TC-DB-005: No Orphan Tickets (FK Constraint Enforced)

**Priority:** P0  
**Slice:** PS-12 (`test_integrity_checks.py`)  
**Test function:** `test_no_orphan_tickets_without_project`

**Steps:**
1. Seed valid project + ticket via API.
2. Verify direct SQL `INSERT` of a ticket with a non-existent `project_id` raises `ForeignKeyViolation`.
3. `LEFT JOIN tickets → projects WHERE projects.id IS NULL` (among prefixed rows and entire table); assert zero orphans.

**Expected:**
- FK constraint prevents orphan ticket creation at DB level; no orphan tickets exist.

## TC-DB-006: No Orphan Comments (FK Constraint Enforced)

**Priority:** P0  
**Slice:** PS-12 (`test_integrity_checks.py`)  
**Test function:** `test_no_orphan_comments_without_ticket`

**Steps:**
1. Seed valid project + ticket via API; insert a valid comment via SQL.
2. Verify direct SQL `INSERT` of a comment with a non-existent `ticket_id` raises `ForeignKeyViolation`.
3. `LEFT JOIN comments → tickets WHERE tickets.id IS NULL` (among prefixed rows and entire table); assert zero orphans.

**Expected:**
- FK constraint prevents orphan comment creation at DB level; no orphan comments exist.

## TC-DB-007: No Duplicate Primary Keys Across All Tables

**Priority:** P1  
**Slice:** PS-12 (`test_integrity_checks.py`)  
**Test function:** `test_no_duplicate_primary_keys`

**Steps:**
1. Seed a project, ticket, and comment (comment via SQL) via API/SQL.
2. For each table (`projects`, `tickets`, `comments`): `SELECT id, COUNT(*) ... GROUP BY id HAVING COUNT(*) > 1` among prefixed rows; assert empty result set.

**Expected:**
- Primary keys are unique across all three tables.

## TC-DB-008: No Duplicate Project Names Among Test Rows

**Priority:** P2  
**Slice:** PS-12 (`test_integrity_checks.py`)  
**Test function:** `test_no_duplicate_project_names_among_test_rows`

**Steps:**
1. Seed 3 projects via API with unique names.
2. `SELECT name, COUNT(*) FROM projects WHERE name LIKE 'ps12-test-%' GROUP BY name HAVING COUNT(*) > 1`; assert no duplicates.

**Expected:**
- Project names are unique among test rows (business rule documented; schema does not enforce UNIQUE on `projects.name`).

## TC-DB-009: No Duplicate Ticket Titles Per Project

**Priority:** P2  
**Slice:** PS-12 (`test_integrity_checks.py`)  
**Test function:** `test_no_duplicate_ticket_titles_per_project_among_test_rows`

**Steps:**
1. Seed a project; seed 3 tickets with unique titles via API.
2. `SELECT project_id, title, COUNT(*) FROM tickets WHERE title LIKE 'ps12-test-%' GROUP BY project_id, title HAVING COUNT(*) > 1`; assert no duplicates.

**Expected:**
- Ticket titles are unique per project among test rows (business rule documented; schema does not enforce this).

## TC-DB-010: Status CHECK Constraint Rejects Invalid Values

**Priority:** P0  
**Slice:** PS-12 (`test_integrity_checks.py`)  
**Test function:** `test_status_check_constraint_rejects_invalid_values`

**Steps:**
1. Seed a project via API.
2. Direct SQL `INSERT` into `tickets` with `status = 'not-a-valid-status'`; expect `psycopg.errors.CheckViolation`.
3. Assert the row was NOT inserted (`SELECT ... WHERE id` returns None).

**Expected:**
- CHECK constraint on `tickets.status` rejects invalid values at DB level.

## TC-DB-011: Priority CHECK Constraint Rejects Invalid Values

**Priority:** P0  
**Slice:** PS-12 (`test_integrity_checks.py`)  
**Test function:** `test_priority_check_constraint_rejects_invalid_values`

**Steps:**
1. Seed a project via API.
2. Direct SQL `INSERT` into `tickets` with `priority = 'not-a-valid-priority'`; expect `psycopg.errors.CheckViolation`.
3. Assert the row was NOT inserted (`SELECT ... WHERE id` returns None).

**Expected:**
- CHECK constraint on `tickets.priority` rejects invalid values at DB level.

## TC-DB-012: NOT NULL Constraints on Required Columns Enforced

**Priority:** P0  
**Slice:** PS-12 (`test_integrity_checks.py`)  
**Test function:** `test_not_null_constraints_on_required_columns`

**Steps:**
1. Seed a project via API.
2. Direct SQL `INSERT` with NULL `project_id` on `tickets` → expect `NotNullViolation`.
3. Direct SQL `INSERT` with NULL `title` on `tickets` → expect `NotNullViolation`.
4. Seed a ticket; direct SQL `INSERT` with NULL `author` on `comments` → expect `NotNullViolation`.
5. Direct SQL `INSERT` with NULL `content` on `comments` → expect `NotNullViolation`.

**Expected:**
- NOT NULL constraints on required columns (`tickets.project_id`, `tickets.title`, `comments.author`, `comments.content`) enforced at DB level.

## TC-DB-013: Non-Empty / Whitespace-Only String Constraints Enforced (DB + API)

**Priority:** P2  
**Slice:** PS-12 (`test_integrity_checks.py`)  
**Test function:** `test_non_empty_string_constraints_on_text_columns` (rewritten for PS-21)

**Steps:**
1. Seed a project via API.
2. Direct SQL `INSERT` into `projects` with `name = ''` → expect `psycopg.errors.CheckViolation`; assert row NOT inserted.
3. Direct SQL `INSERT` into `tickets` with `title = '   '` → expect `psycopg.errors.CheckViolation`; assert row NOT inserted.
4. Direct SQL `INSERT` into `comments` with `author = '   '` → expect `psycopg.errors.CheckViolation`; assert row NOT inserted.
5. Direct SQL `INSERT` into `comments` with `content = '   '` → expect `psycopg.errors.CheckViolation`; assert row NOT inserted.
6. API layer (Pydantic validator + `Field(min_length=1)`) rejects empty/whitespace-only strings on `ProjectBase.name`, `TicketBase.title`, `CommentBase.author`, `CommentBase.content`, and optional fields in `TicketUpdate.title`/`TicketUpdate.description` with HTTP 422.

**Expected:**
- `CHECK (trim(col) <> '')` on `projects.name`, `tickets.title`, `comments.author`, `comments.content` rejects empty and whitespace-only strings at DB level (direct SQL inserts fail).
- API layer returns HTTP 422 for whitespace-only / empty strings.

## TC-DB-014: FK Constraint Rejects Invalid project_id on Ticket Insert

**Priority:** P0  
**Slice:** PS-12 (`test_integrity_checks.py`)  
**Test function:** `test_fk_constraint_rejects_invalid_project_id_on_ticket_insert`

**Steps:**
1. Direct SQL `INSERT` into `tickets` with a non-existent `project_id`; expect `psycopg.errors.ForeignKeyViolation`.
2. Assert the row was NOT inserted (`SELECT ... WHERE id` returns None).

**Expected:**
- FK constraint `tickets.project_id → projects.id` enforced at DB level.

## TC-DB-015: FK Constraint Rejects Invalid ticket_id on Comment Insert

**Priority:** P0  
**Slice:** PS-12 (`test_integrity_checks.py`)  
**Test function:** `test_fk_constraint_rejects_invalid_ticket_id_on_comment_insert`

**Steps:**
1. Direct SQL `INSERT` into `comments` with a non-existent `ticket_id`; expect `psycopg.errors.ForeignKeyViolation`.
2. Assert the row was NOT inserted (`SELECT ... WHERE id` returns None).

**Expected:**
- FK constraint `comments.ticket_id → tickets.id` enforced at DB level.

## TC-DB-016: Cascade Delete Removes Comments

**Priority:** P0  
**Slice:** PS-12 (`test_integrity_checks.py`)  
**Test function:** `test_cascade_delete_ticket_removes_comments`

**Steps:**
1. Seed a project + ticket via API; insert 3 comments directly via SQL.
2. Direct SQL `DELETE FROM tickets WHERE id = ...` (simulating cascade trigger).
3. Assert ticket row gone; assert each comment row gone (`SELECT ... WHERE id` returns None for each).

**Expected:**
- `ON DELETE CASCADE` from `tickets` → `comments` works at DB level.

## TC-DB-017: Ticket Count Matches API vs DB

**Priority:** P1  
**Slice:** PS-12 (`test_integrity_checks.py`)  
**Test function:** `test_ticket_count_matches_api_vs_db`

**Steps:**
1. Seed a project via API.
2. Seed exactly 3 tickets via API; record their IDs.
3. `SELECT COUNT(*) FROM tickets WHERE title LIKE 'ps12-test-%'`; assert count == 3.
4. Assert each seeded ticket ID exists in DB (`SELECT ... WHERE id` returns a row for each).
5. `GET /tickets/{id}` for each seeded ticket ID → HTTP 200 with matching ticket body.

**Expected:**
- DB count matches seeded count; every seeded ticket persisted.

## TC-DB-018: Status Distribution Matches Seeded Counts

**Priority:** P1  
**Slice:** PS-12 (`test_integrity_checks.py`)  
**Test function:** `test_status_distribution_matches_seeded_counts`

**Steps:**
1. Seed a project via API.
2. Seed tickets with statuses: 2× open, 2× in_progress, 1× resolved, 1× closed via API.
3. `SELECT status, COUNT(*) ... GROUP BY status` among prefixed tickets; assert distribution matches seeded counts exactly.

**Expected:**
- DB `GROUP BY status` distribution matches the seeded status counts.

## TC-DB-019: Priority Distribution Matches Seeded Counts

**Priority:** P1  
**Slice:** PS-12 (`test_integrity_checks.py`)  
**Test function:** `test_priority_distribution_matches_seeded_counts`

**Steps:**
1. Seed a project via API.
2. Seed tickets with priorities: 1× low, 2× medium, 1× high, 1× critical via API.
3. `SELECT priority, COUNT(*) ... GROUP BY priority` among prefixed tickets; assert distribution matches seeded counts exactly.

**Expected:**
- DB `GROUP BY priority` distribution matches the seeded priority counts.

## TC-DB-020: Project / Ticket / Comment Counts Consistency

**Priority:** P1  
**Slice:** PS-12 (`test_integrity_checks.py`)  
**Test function:** `test_project_ticket_comment_counts_consistency`

**Steps:**
1. Seed 2 projects via API.
2. Seed 2 tickets per project via API (4 total).
3. Seed 2 comments per ticket via SQL (8 total).
4. `SELECT p.id, COUNT(DISTINCT t.id), COUNT(DISTINCT c.id) FROM projects ... LEFT JOIN tickets ... LEFT JOIN comments ... GROUP BY p.id`; assert each project has 2 tickets and 4 comments.

**Expected:**
- Referential integrity counts consistent: each ticket belongs to a project; each comment to a ticket.

## TC-DB-021: Row Counts Unchanged After Rejected API Operations

**Priority:** P2  
**Slice:** PS-12 (`test_integrity_checks.py`)  
**Test function:** `test_row_counts_unchanged_after_rejected_api_operations`

**Steps:**
1. Seed a project + one valid ticket via API; capture baseline counts for `projects`, `tickets`, `comments`.
2. Submit rejected API operations: missing `title` (422), non-UUID `project_id` (422), nonexistent ticket PATCH/DELETE (404), invalid status/priority (≥ 400), nonexistent project FK (≥ 400).
3. Assert row counts for all three tables unchanged after all rejected operations.

**Expected:**
- Failed API operations do not change any table row counts.

## TC-DB-022: Aggregate Counts Stable (Prefix Filtering Works)

**Priority:** P2  
**Slice:** PS-12 (`test_integrity_checks.py`)  
**Test function:** `test_aggregate_counts_including_non_test_data_are_stable`

**Steps:**
1. Capture baseline total counts for `projects`, `tickets`, `comments` (all rows, not just prefixed).
2. Seed one PS-12 project, ticket, and comment.
3. Assert each total count increased by exactly 1.
4. Clean up the test rows; assert counts return to baseline.

**Expected:**
- Test prefix filtering works; no accidental counting of production/other-slice data.

## TC-DB-023: No PS-12 Rows Remain After Test Session

**Priority:** P2  
**Slice:** PS-12 (`test_integrity_checks.py`)  
**Test function:** `test_no_ps12_rows_remain_after_test_session`

**Steps:**
1. Runs last (by pytest name ordering).
2. For each table/column (`projects.name`, `tickets.title`, `comments.content`): `SELECT COUNT(*) ... WHERE <column> LIKE 'ps12-test-%'`; assert count == 0.

**Expected:**
- Cleanup fixtures work; no leftover PS-12 test rows remain after the session.

## TC-DB-024: GET /tickets/{id} Returns 200 / 404

**Priority:** P1  
**Slice:** PS-12 (`test_tickets_persistence.py`)  
**Test function:** `test_get_ticket_by_id`

**Steps:**  
1. Seed a project and create a ticket via API; record the ticket ID.  
2. `GET /tickets/{id}` with the seeded ID → assert HTTP 200 and body matches (id, project_id, title, status, priority, description, created_at, updated_at).  
3. `GET /tickets/{id}` with a non-existent UUID → assert HTTP 404.

**Expected:**  
- Existing ticket retrievable via API with full body.  
- Nonexistent ticket returns HTTP 404 with clear error message.

## TC-DB-025: Whitespace-Only Strings Rejected at API Layer (HTTP 422)

**Priority:** P2  \
**Slice:** PS-21 (`test_tickets_persistence.py`)  \
**Test function:** `test_whitespace_only_strings_rejected_by_api`

**Steps:**

1. Seed a project via API (needed for ticket create/patch targets).
2. `POST /projects/` with `{"name": "   "}` → assert HTTP 422.
3. `POST /tickets/` with `{"title": "   "}` → assert HTTP 422.
4. `PATCH /tickets/{id}` with `{"title": "   "}` → assert HTTP 422.
5. `PATCH /tickets/{id}` with `{"description": "   "}` → assert HTTP 422.
6. After each rejection, assert `projects` and `tickets` row counts unchanged.

**Expected:**

- Whitespace-only strings rejected with HTTP 422 on `ProjectBase.name`, `TicketBase.title`, and optional `TicketUpdate.title`/`TicketUpdate.description`.
- No rows inserted or updated by rejected API operations.

## TC-DB-026: Whitespace-Only / Empty Strings Rejected by DB CHECK Constraint

**Priority:** P2  \
**Slice:** PS-21 (`test_integrity_checks.py`)  \
**Test function:** `test_non_empty_string_constraints_on_text_columns` (rewritten for PS-21)

**Steps:**

1. Seed a project via API (FK validity for `tickets`/`comments` inserts).
2. Direct SQL `INSERT` into `projects` with `name = ''` → `psycopg.errors.CheckViolation`; assert row NOT inserted.
3. Direct SQL `INSERT` into `tickets` with `title = '   '` → `psycopg.errors.CheckViolation`; assert row NOT inserted.
4. Direct SQL `INSERT` into `comments` with `author = '   '` → `psycopg.errors.CheckViolation`; assert row NOT inserted.
5. Direct SQL `INSERT` into `comments` with `content = '   '` → `psycopg.errors.CheckViolation`; assert row NOT inserted.

**Expected:**

- `CHECK (trim(col) <> '')` rejects empty and whitespace-only strings at DB level for `projects.name`, `tickets.title`, `comments.author`, `comments.content`.
- Direct SQL inserts bypassing the API still fail; no dirty rows left behind.

## Maintenance

**When to Update:**
- New test added in `tests/` → add a row to the traceability matrix + a TC-DB block here.
- Endpoint/schema change → update affected TC blocks + TEST_PLAN.md scope/risk sections.
- New test function → assign next `TC-DB-###` ID, map in matrix, update this file.

**Version History:**

| Version | Date | Author | Changes |
|---|---|---|---|
| 1.0 | 2026-12-21 | Dmitry Zorin | Initial test cases (TC-DB-001 to TC-DB-023) covering all tests in `test_tickets_persistence.py` (PS-11) and `test_integrity_checks.py` (PS-12) |
| 1.1 | 2026-12-21 | Dmitry Zorin | PS-20: Added TC-DB-024 (GET /tickets/{id} → 200/404); tightened TC-DB-004/TC-DB-021 expected status codes (409/422 instead of ≥400); updated TC-DB-013 to reflect Pydantic `min_length=1` enforcement |
| 1.2 | 2026-12-21 | Dmitry Zorin | PS-21: TC-DB-013 updated (DB `CHECK (trim(col) <> '')` enforced on projects.name/tickets.title/comments.author/comments.content); TC-DB-025 (API 422 on whitespace-only strings) and TC-DB-026 (DB CheckViolation on whitespace-only/empty strings) added |
