# Agent Instructions — Personal-site_api-db-integrity

## 1. Repository Role & Scope
- This is a **standalone public API + Database Integrity test repository** for a FastAPI backend backed by PostgreSQL 16 (raw SQL via `psycopg[binary]`, no ORM).
- All tests target the local FastAPI server via `API_BASE_URL` (default `http://localhost:8000`) and assert persistence directly in PostgreSQL via `DATABASE_URL`.
- Do NOT add application source changes outside `app/`/`sql/` without task scope; do not modify `Personal-site` or `Personal-site_QA`.

## 2. Skills & QA Standards
- Always leverage QA project context in `.agents/qa-project-context.md`.
- Keep `docs/qa/TEST_PLAN.md` and `docs/qa/TEST_CASES.md` synchronized with any changes in `tests/`.
- Reusable QA skills are installed under `.cline/skills/` (`api-testing`, `database-testing`, `ci-cd-integration`, `test-planning`, `test-reliability`, `qa-report-humanizer`).

## 3. Session & Workflow Hygiene
- **One session = one narrow step:** Keep tasks focused so context stays lean and predictable.
- **Fail-fast recovery via Git & fresh sessions:** If a session hangs, loops, or hits provider errors, do not force-recover a bloated chat history. Check `git status`, reset unwanted uncommitted changes cleanly if needed, and start a fresh session scoped strictly to that single step using repository files as the source of truth.
- **Clean checkpoints:** Run `pytest` before committing completed work (when PostgreSQL + API server are available locally). For new or substantially rewritten tests, also complete the Negative Assertion Verification gate (3× anti-flake stability pass → temporary assertion sabotage → confirm failure → revert → final run → `git diff` with zero residual mutations) before opening the PR — see `.cline/skills/test-reliability/SKILL.md`, "New Test Creation Workflow".

## 4. Agent Rules

### 4.1 Repo Verification
- Before any edit, confirm the current repository matches the task's assigned/target repo (Jira `repo:` field or task assignment). The target for this repository is `Personal-site_api-db-integrity`. If the local repo does not match the assigned target, stop and report the mismatch — do not proceed with edits.

### 4.2 Task Branches
- Do task work on `test/`/`fix/`/`docs/` branches keyed to the task (e.g., `docs/standardize-qa-agents-and-skills`) created from `main`. Never push task work directly to `main`; merge only after human review via PR/diff. Owner-directed sessions are the documented exception and may commit directly to `main`.
- After pushing the task branch, open a Pull Request against `main` using `gh pr create` with a concise summary of changes and verification. If `gh` is not installed, unauthenticated, or returns an error, stop and report clearly — do not fall back to pushing to `main`. Never merge the PR; leave review, approval/decline, and merge to the owner.

### 4.3 Jira Key Linking
- Keep task keys (e.g. `PS-11`, `PS-12`) linked to test cases, plans, and specs when introduced. Do not duplicate full documentation content unnecessarily.

### 4.4 Jira workflow (Stage 4)
- Manual issue fetch: `C:\Work\QA_Practice\scripts\jira-fetch.js PS-XX` (read-only `GET /rest/api/3/issue/{key}`).
- `/jira PS-XX` workflow: `.clinerules/workflows/jira.md` — admission gate requires repo match
  (`repo:...` label = `Personal-site_api-db-integrity`), active status (`To Do` / `In Progress` / `For Agent`),
  and clear Acceptance Criteria before any edit; no autonomous Jira writes.

## KB Retro (session-end)

Trigger: on explicit wrap-up/retro requests, and before closing non-trivial tasks.

Record ONLY high-signal lessons, reusable patterns, or verified prompt templates; skip routine edits.

Reference: `C:\Work\QA_Practice\_kb-blueprint\INDEX.md`.

Maintenance / GC check (lightweight, each retro):
- Broken links in `INDEX.md`.
- Stale hypotheses in `_kb-blueprint\05-dos-and-donts.md` and `_kb-blueprint\_inbox-retro.md`.
- Deduplication: update existing entries instead of cloning contradictions.

Post-update report (short), listing:
- **Added**: new rules/templates/patterns captured.
- **Updated**: existing entries refreshed or corrected.
- **Discarded (noise)**: notes dropped as not reusable.
- **Secret/PII check**: confirm no real tokens, keys, credentials, emails, or incident IDs under `_kb-blueprint/`.
