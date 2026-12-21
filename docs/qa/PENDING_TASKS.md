# QA Automation — Pending Tasks Tracker

Repository: https://github.com/DmitryZorin/Personal-site_api-db-integrity  
Companion site repo: the portfolio site repository (kept separate; do not modify)

Concise tracker for deferred QA/test-automation work agreed during sessions. Keep entries current: move completed items out (or mark done with date/commit), and record newly agreed deferrals here instead of relying on chat memory.

Stage key: `test` (test-automation work), `later` (no fixed stage yet).

| # | Task | Stage | Why deferred | Completion criteria |
|---|------|-------|--------------|---------------------|
> **No open QA/test-automation tasks.** PS-20 (PR #10) and PS-21 (PR #11) are both merged into `main` and tracked below.

## Completed

| 1 | PS-20: Map DB constraint violations to 4xx, add non-empty schema validation, add GET /tickets/{id}, fix test ordering | done | DONE 2026-12-21 (commit `e28d1aa`, PR #10) — merged into `main` | error mapping in routers (FK→409, CHECK→422, Unique→409); `min_length=1` in `app/schema.py`; `GET /tickets/{id}` with tests; explicit pytest ordering for cleanup verification via `pytest_collection_modifyitems`; `pytest` passes; privacy/hygiene check clean |

| 2 | PS-21: Reject whitespace-only strings across API and DB layers; manual CI trigger | test | DONE 2026-12-22 (commit `c0aa2e0`, PR #11) — PR #11 merged to `main`; API returns HTTP 422 for whitespace-only strings on ProjectBase.name, TicketBase.title, CommentBase.author/content, TicketUpdate.title/description; DB `CHECK (trim(col) <> '')` on projects.name/tickets.title/comments.author/comments.content; `projects.py` maps CheckViolation → 422 (tickets.py already does); CI gains `workflow_dispatch:`; TC-DB-025/TC-DB-026 added and pass; docs synced |

All prior PS-11/PS-12 tests remain traced in `docs/qa/TEST_CASES.md` (TC-DB-001 to TC-DB-026).

## Rules

- At session start: skim this file and surface a brief summary of open tasks to the owner.
- When a task is newly deferred by agreement: add a row here in the same session/commit.
- When a task completes: remove it or mark it done with date + commit hash; do not leave stale open items.
- This file is the short-lived "what's actually still open" list for QA automation.
