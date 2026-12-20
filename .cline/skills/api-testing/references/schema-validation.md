# Schema Validation — API Testing (FastAPI + requests)

## Why schema validation

A response that adds a nullable field or quietly drops one slips past `toHaveProperty`-style spot-checks and silently breaks the consumer. Schema-as-contract tests catch that drift in CI, not prod.

## Approaches (in priority order)

### 1. Pydantic model validation (preferred — FastAPI native)

FastAPI already uses Pydantic for request/response serialization. Reuse the same Pydantic models in tests:

```python
from app.schema import TicketOut  # the app's own response model

response = requests.post(TICKETS_URL + "/", json=payload, timeout=10)
assert response.status_code == 201
TicketOut.model_validate(response.json())  # raises ValidationError on shape drift
```

Having both the API and the tests import the same schema file means a response-shape change fails consumer tests immediately.

### 2. Exact key-set + field-type check (fallback when no schema library)

If Pydantic models aren't importable from tests, assert the exact key set and the type of every field in one helper reused by every test:

```python
def assert_ticket_shape(body):
    expected_keys = {"id", "project_id", "title", "status", "priority", "description", "created_at", "updated_at"}
    assert set(body.keys()) == expected_keys, f"keys mismatch: {set(body.keys())}"
    assert isinstance(body["id"], str)
    assert isinstance(body["title"], str)
    assert isinstance(body["status"], str)
    assert body["status"] in {"open", "in_progress", "resolved", "closed"}
    assert body["priority"] in {"low", "medium", "high", "critical"}
```

That still fails on an added, missing, or retyped field. Document in the report that a schema library was unavailable.

### 3. JSON Schema (AJV-style) — when an OpenAPI spec exists

If an OpenAPI/Swagger spec is available, compile JSON Schema from it and validate responses. Auto-generate schemas (`orval`, `openapi-zod-client`) for spec-first teams; add Schemathesis as a CI job to fuzz the live API against the spec.

## What to validate per response

| Item | Assertion |
|------|-----------|
| Status code | 201/200/204/404/422/4xx as documented |
| Response shape | Exact key set + field types (Pydantic or helper) |
| Enum fields | `status ∈ {open,in_progress,resolved,closed}`, `priority ∈ {low,medium,high,critical}` |
| Timestamps | `created_at` and `updated_at` are present and non-null |
| Headers | `content-type` contains `application/json` |
| Business fields | `title` starts with the test prefix; `description` matches |

## Anti-Patterns

- **Spot-checking individual fields only** — misses added/dropped/retyped fields.
- **Asserting `toHaveProperty` on every field** — brittle and verbose; use a schema or exact key-set check instead.
- **Validating only happy-path responses** — error responses (422, 404) have contracts too; validate their shape.
- **Hard-coding expected IDs** — IDs are UUIDs generated server-side; assert format, not value.
