---
name: api-testing
description: >-
  Test REST API endpoints with pytest + requests + psycopg[binary]. Covers
  schema validation, auth flow testing, CRUD lifecycle tests, error and header
  validation, pagination, and performance assertions against a live FastAPI
  backend backed by PostgreSQL 16. Use when: "API test," "endpoint test," "REST
  test," "schema validation," "pytest requests," "FastAPI test." Not for:
  consumer-driven contract verification — use contract-testing; browser UI
  flows — use playwright-automation; database integrity checks — use
  database-testing. Related: database-testing, contract-testing,
  ci-cd-integration, test-data-management.
license: MIT
metadata:
  author: kindlmann
  version: "2.0"
  category: automation
---

<objective>
A response that adds a nullable field or quietly drops one slips past
spot-checks and silently breaks the frontend in production. Schema-as-contract
tests catch that drift in CI, not prod. This skill produces REST API tests that
assert response shape, status codes, headers, auth boundaries, and timing —
against a real FastAPI + PostgreSQL test environment, not a mocked stand-in.
</objective>

## Discovery Questions

Check `.agents/qa-project-context.md` first — if it exists, use it and skip anything already answered there. Then:

1. **Auth mechanism?** JWT, API key, OAuth 2.0, or session cookies — each needs a different fixture strategy.
2. **Is there an OpenAPI/Swagger spec?** If yes, derive Pydantic schemas as contracts and consider spec-driven fuzzing.
3. **Dedicated test database?** Tests write real rows via `requests` against a running server and assert persistence directly in PostgreSQL via `psycopg`; they never rely on cross-process transaction rollback.

## Core Principles

1. **Test contracts, not implementations.** Assert on response shape, status codes, and headers — not on internal logic.
2. **Schema validation catches drift before it breaks consumers.** A failing schema test means you caught a breaking change before your frontend did.
3. **Auth flows are tests too.** Test login, logout, expiry and permission contracts. A cleared client cookie does not prove the server revoked the session.
4. **Response time is a testable assertion.** Performance regressions caught in CI are cheaper than production incidents.
5. **Never hard-code credentials, tokens, or connection strings.** Use environment variables (`API_BASE_URL`, `DATABASE_URL`) and fail fast if missing.

## Tooling

| Tool | Best for | Why |
|------|----------|-----|
| `pytest` + `requests` | Automated API tests in the test runner | This skill's focus; runs against a live FastAPI server |
| `psycopg[binary]` | Direct DB assertions | Verify API → DB persistence, not just HTTP 201 |
| `pytest` fixtures | Setup / teardown | Isolated test data, deterministic cleanup |

## Test Patterns

Cover each endpoint with a happy-path test plus at least one error-path test.

- **CRUD lifecycle** — create, read, update, delete, then verify the 404. Carry the resource id across steps; each test seeds its own uniquely named project/ticket and cleans up deterministically.
- **Auth flows** — login success, invalid credentials, expiry, logout/revocation and permission boundaries. Assert the documented status and body.
- **Error responses** — 400 (malformed body), 422 (validation with field details), 429 (rate limit + `retry-after`). Do not ship happy-path-only suites.
- **Response headers** — assert `content-type`, `cache-control`, and rate-limit headers directly, unconditionally.
- **Pagination** — first-page metadata, out-of-bounds empty page, rejection of invalid page size.
- **Persistence (API → DB)** — after every write, query PostgreSQL directly via `psycopg` and assert the row was actually stored with expected columns/values.

See `references/test-patterns.md` for runnable implementations plus performance assertions.

## Workflow Evidence

An HTTP success or final happy state can miss an incorrect intermediate transition. Choose observations that distinguish the promised effect from a plausible broken one:

- **Persistence:** read or restart immediately after the operation being tested, before a later write can save its state on its behalf. Check rollback before retry, and successful recovery afterward.
- **Calculated values:** use independently known unit values and more than one composition. One correct aggregate can hide two compensating mistakes.
- **Idempotency:** assert one durable business effect after concurrent duplicates and after restart. Repeated DELETE may return 204 then 404 if that is the contract.

Keep a healthy control and a deliberately broken control for each critical assertion when evaluating test quality. New or substantially rewritten tests must pass the Negative Assertion Verification gate (see `.cline/skills/test-reliability/SKILL.md`, "New Test Creation Workflow") before the PR is opened.
