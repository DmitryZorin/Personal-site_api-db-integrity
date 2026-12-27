# Cline Workflow — `/jira` (Stage 4.1)

**Applies to:** `Personal site`, `Personal-site_QA`, `Personal-site_api-db-integrity`.
**Shared script:** `C:\Work\QA_Practice\scripts\jira-fetch.js` (read-only `GET /rest/api/3/issue/{key}` only).

## Trigger
Invoke `/jira PS-XX` (e.g. `/jira PS-42`). The key must match `^[A-Z]+-\d+$`.

## Step 1 — Read-only Jira fetch
Run `node C:\Work\QA_Practice\scripts\jira-fetch.js PS-XX` and read the Markdown brief.
The script performs `GET /rest/api/3/issue/{key}` only — no POST / PUT / DELETE and no issue mutations.

## Step 2 — Admission Gate (anti-loop & misrouted-start guard)
All three checks must pass before any code edit:

1. **Repo match.** The `repo:...` label on the issue must match the current workspace
   repository (`Personal site` / `Personal-site_QA` / `Personal-site_api-db-integrity`).
   Mismatch → stop and report; do not edit anything.

2. **Active status.** Issue status must be `To Do`, `In Progress`, or `For Agent`.
   `New / Triage`, `In Review`, `Done`, `Rejected`, or `Won't Fix` → stop without editing code.
   Status changes are the owner's triage decision; the agent never transitions Jira
   during an interactive session (including moving an issue to `Blocked`).

3. **AC / description clarity.** The description and Acceptance Criteria must be clear
   enough to act on. If unclear or missing → stop right in the Cline chat and ask the
   user specific questions. Do NOT transition Jira to `Blocked`.

## Step 3 — On gate pass
1. Propose a plan (branch, changes, verification) and wait for owner go-ahead.
2. Branch off up-to-date `main` using the `PS-XX` key (e.g. `fix/PS-42-slug`);
   never push task work to `main`.
3. Cap automated fix retries at 2 attempts on test failures; then stop and ask.
4. Run KB Retro at wrap-up (**Added / Updated / Discarded (noise) / Secret-PII check**;
   see `_kb-blueprint\INDEX.md`).

## Step 4 — Handoff
Push the feature branch and prepare a PR description (title starts with `PS-XX`).
Leave review/approval/decline and merge to the owner — never merge your own PR,
and never push directly to `main`.

## Anti-loop contract
- The agent acts **only** on an explicit `/jira PS-XX` invocation.
- No autonomous reaction to Jira field/label updates, no polling, no scheduled runs.
- No Jira status mutations — `jira-fetch.js` is strictly read-only (`GET` only).
- One Jira key ↔ one branch ↔ one PR.