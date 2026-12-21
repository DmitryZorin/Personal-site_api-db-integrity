# QA Automation — Pending Tasks Tracker

Repository: https://github.com/DmitryZorin/Personal-site_api-db-integrity  
Companion site repo: the portfolio site repository (kept separate; do not modify)

Concise tracker for deferred QA/test-automation work agreed during sessions. Keep entries current: move completed items out (or mark done with date/commit), and record newly agreed deferrals here instead of relying on chat memory.

Stage key: `test` (test-automation work), `later` (no fixed stage yet).

| # | Task | Stage | Why deferred | Completion criteria |
|---|------|-------|--------------|---------------------|
| 1 | PS-20: Map DB constraint violations to 4xx, add non-empty schema validation, add GET /tickets/{id}, fix test ordering | test | New work agreed in PS-20 planning | error mapping in routers (FK→409, CHECK→422, Unique→409); `min_length=1` in `app/schema.py`; `GET /tickets/{id}` with tests; explicit pytest ordering for cleanup verification via `pytest_collection_modifyitems`; `pytest` passes; privacy/hygiene check clean |

> **No open QA/test-automation tasks.** All current tests in `tests/test_tickets_persistence.py` (PS-11) and `tests/test_integrity_checks.py` (PS-12) are traced in `docs/qa/TEST_CASES.md` (TC-DB-001 to TC-DB-023). The companion site API + database feature is tracked in this repo's own roadmap; QA tasks for future features will be logged here once the feature lands.

## Rules

- At session start: skim this file and surface a brief summary of open tasks to the owner.
- When a task is newly deferred by agreement: add a row here in the same session/commit.
- When a task completes: remove it or mark it done with date + commit hash; do not leave stale open items.
- This file is the short-lived "what's actually still open" list for QA automation.
