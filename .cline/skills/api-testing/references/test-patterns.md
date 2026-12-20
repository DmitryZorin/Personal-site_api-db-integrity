# Test Patterns — API Testing (FastAPI + requests + psycopg)

Cover each endpoint with a happy-path test plus at least one error-path test.

## 1. CRUD lifecycle

A `describe`-style block (or sequential tests) that creates, reads, updates, deletes, then verifies the 404. Carries the resource id across steps; each test seeds its own uniquely named project/ticket and cleans up deterministically.

```python
def test_crud_lifecycle(cleanup_tracker):
    # Create project
    project_id = seed_project()  # POST /projects, assert 201
    cleanup_tracker("projects", [project_id])

    # Create ticket
    ticket_id, body = create_ticket(project_id, status="open")  # POST /tickets, assert 201
    cleanup_tracker("tickets", [ticket_id])

    # Read (GET /projects/{id}) — assert project intact
    # Update (PATCH /tickets/{id}) status → in_progress — assert 200 + DB status
    # Delete (DELETE /tickets/{id}) — assert 204 + ticket gone from DB
    # Verify GET /tickets/{id} → 404
```

## 2. Auth flows

Login success, invalid credentials, expiry, logout/revocation and permission boundaries. Assert the documented status and body. A resource may deliberately return indistinguishable 404s for foreign and unknown IDs.

## 3. Error responses

400 (malformed body), 422 (validation with field details), 429 (rate limit + `retry-after`). Do not ship happy-path-only suites.

```python
def test_missing_title_rejected(cleanup_tracker):
    project_id = seed_project()
    cleanup_tracker("projects", [project_id])
    response = requests.post(TICKETS_URL + "/", json={"project_id": project_id}, timeout=10)
    assert response.status_code == 422  # missing required 'title'
    # Row count unchanged
    assert count_rows(...) == before
```

## 4. Response headers

Assert headers directly, unconditionally:

```python
headers = response.headers()
assert headers["content-type"].contains("application/json")
```

Do not gate the assertion behind `if rate_limited` — that may never fire.

## 5. Pagination

First-page metadata, out-of-bounds empty page, rejection of invalid page size.

## 6. Persistence (API → DB) — the key integration assertion

After every API write, query PostgreSQL directly via `psycopg` and assert the row was actually stored:

```python
row = fetch_ticket(db_cursor, ticket_id)
assert row is not None
assert row["title"] == body["title"]
assert row["status"] == body["status"]
```

## 7. Performance assertions

Response time is a testable assertion. Assert a hot endpoint responds within a budget (e.g. 500ms), payloads stay under a size ceiling, and the API survives a burst of concurrent requests without 5xx.

```python
import time
start = time.time()
response = requests.get(f"{PROJECTS_URL}/{project_id}", timeout=10)
elapsed_ms = (time.time() - start) * 1000
assert elapsed_ms < 500, f"too slow: {elapsed_ms}ms"
```

## Anti-Patterns

- **Happy-path-only suites** — miss rejection behavior.
- **No cleanup after test data creation** — pollutes the database; use `cleanup_tracker` fixture teardown.
- **Mocking the database** — API tests verify the contract from the consumer's perspective; mock only genuine third parties you don't own.
- **Hard-coded auth tokens** — tokens expire and rotate; acquire dynamically via a login fixture.
- **Testing against production** — run against a dedicated test environment or local instance.
