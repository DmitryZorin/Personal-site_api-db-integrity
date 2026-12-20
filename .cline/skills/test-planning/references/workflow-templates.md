# Workflow Templates — Test Planning (6 steps)

## Step 1: Feature Analysis and Decomposition — template

| Feature | Testable Unit | Scenario Category | Pass/Fail Criterion |
|---------|--------------|-------------------|---------------------|
| POST /tickets | create ticket | happy path | 201 + row persisted |
| POST /tickets | missing title | validation | 422, row count unchanged |
| PATCH /tickets/{id} | status transition | happy path | 200 + `updated_at` advances |
| DELETE /tickets/{id} | cascade delete | integration | ticket + comments gone, project intact |

Walk every feature against: happy path, validation, error conditions, edge cases, concurrency/race conditions, integration points.

## Step 2: Requirements-to-Test Coverage Mapping — template

| Requirement ID | Requirement | Test Case IDs | Status | GAP note |
|----------------|-------------|---------------|--------|----------|
| PS-11.1 | Ticket persisted in DB | TC-DB-001 | Done | |
| PS-11.2 | Status transitions | TC-DB-002 | Done | |
| PS-12.1 | FK constraint enforced | TC-DB-005, TC-DB-006 | Done | |
| PS-12.2 | CHECK constraint enforced | TC-DB-010, TC-DB-011 | Done | |

Rules: every requirement appears (100% mapping); GAP triggers write/accept/defer; automated tests link to test file/function.

## Step 3: Effort Estimation — worksheet

| Test Type | Count | Write Time/unit | Total Write | Execute Time/unit | Total Execute | Maintenance/qtr |
|-----------|-------|-----------------|-------------|-------------------|---------------|-----------------|
| API + DB integration | N | 2-3 hr | | 30s-2 min | | 30 min |

Roll up to capacity-utilization (target 70-80%, leaving 20-30% buffer). Include "Setup & test data" as a real line (20-40% of effort).

## Step 4: Prioritization Matrix (Risk × Effort) — grid

| | Low Effort | High Effort |
|---|------------|-------------|
| **High Risk** | DO FIRST | DO THIRD |
| **Medium Risk** | DO SECOND | DEFER |
| **Low Risk** | DEFER | SKIP |

Tie-break: within High Risk, low-effort beats high-effort. Never cut buffer to fit more planned work.

## Step 5: Resource Allocation — table

| Person | Role | Allocation | Buffer |
|--------|------|------------|--------|
| | | 70-80% | 20-30% |

Each person carries their own buffer line so a blocker on one person doesn't consume everyone's slack.

## Step 6: Schedule with Buffers — 2-week sprint template

| Day | Activity |
|-----|----------|
| 1 | Environment setup, test data preparation |
| 2-4 | Test execution (continuous) |
| 5 | Bug verification |
| 6 | Test execution (continued) |
| 7-9 | Regression + edge cases |
| 10 | Confirmation only (no new testing) |

Testing starts as soon as features are code-complete; the last day is for confirmation, not starting new testing.
