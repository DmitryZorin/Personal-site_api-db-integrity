---
name: test-reliability
description: >-
  Runtime per-test healing with evidence: flake classification, quarantine
  management, and confidence-scored auto-repair. Goes beyond simple locator
  fallbacks to cover action-level healing, data healing, and observable repair
  workflows. Use when: "flaky test," "test stability," "self-healing locator,"
  "broken locator recovery," "unreliable test," "quarantine flaky test." Not
  for: classifying/clustering CI failures into bug reports — use ai-bug-triage.
  Related: api-testing, ci-cd-integration, qa-metrics, ai-bug-triage.
license: MIT
metadata:
  author: kindlmann
  version: "2.0"
  category: ai-qa
---

<objective>
A retried test that still flakes will eventually fail 3-of-3 during your most
critical release, and a silently auto-repaired test may now verify a different
element entirely. This skill builds suites teams can trust: classified flakes,
environment-aware healing, data healing, and observable repair with confidence
scoring — every automated fix produces evidence a human can review.
</objective>

## Discovery Questions

Check `.agents/qa-project-context.md` first — it carries known flaky areas and
CI environment details. Skip any question it already answers.

- **What is your current flaky test rate?** Check CI failure stats over the last 30 days. Below 2% is healthy; 2-5% needs attention; above 5% is eroding team trust.
- **Where is the pain concentrated?** Locator breakage? Timing? Test data? Environment? If unknown, instrument first (see Flake Classification).
- **How do you handle flaky tests today?** Retry and hope, skip and forget, or something structured? Decides how much process you need to add.
- **What CI environment runs the tests?** Same machine every time or different runners? Consistent or variable resources? Drives the environment-vs-test diagnosis.
- **What is your test data strategy?** Shared database, per-test fixtures, factory seeding, or external services? Decides whether data healing applies.

## Core Principles

1. **Prevention over cure.** Writing a resilient test costs 1x. Investigating a flaky one costs 10x. Losing team trust in the suite costs 100x.
2. **Healing must be observable and reviewable.** Every automated repair produces evidence: what broke, what was tried, what worked, the confidence score. Silent fixes erode trust as fast as silent failures.
3. **Classify before fixing.** The fix for a timing issue is completely different from the fix for a data dependency. Wrong diagnosis wastes effort and can make things worse.
4. **Flaky tests are bugs.** Not annoyances to tolerate. A flaky test either has a test bug (fix the test), reveals an app bug (fix the app), or exposes an environment issue (fix the environment).
5. **Track reliability as a metric, not a feeling.** Measure flaky rate, mean time to heal, quarantine age, and selector stability. What gets measured gets fixed.
6. **Self-healing is a spectrum.** Start with resilient patterns (Level 1), add fallback strategies (Level 2), then environment-aware healing (Level 3), then confidence-scored auto-repair (Level 4). Do not jump to Level 4 before mastering Level 1.

## Flake Classification Framework

Every flaky test has a root cause category. Classifying correctly determines
the fix.

### Categories

| Category | Signal | Root Cause | Fix Direction |
|----------|--------|------------|---------------|
| **Timing** | Timeout errors, passes on retry, worse in CI | Race condition, async operation | Wait for condition, not time |
| **Data dependency** | Fails with other tests, passes alone | Shared state, missing cleanup | Isolate per-test, fixture cleanup |
| **Environment** | Fails on specific runner, correlates with load | Resource contention, network latency | Mock externals, increase resources |
| **Order dependency** | Fails with parallel execution | Depends on another test's side effect | Self-contained setup |
| **Time sensitivity** | Fails at specific times (midnight, month-end) | Uses real clock, date boundary | Mock clock, relative comparisons |
| **External service** | Correlates with third-party status | Real HTTP calls in tests | Mock external APIs |

### Classification Decision Tree

```
Test is flaky
│
├── Does it pass when run alone?
│   ├── YES → ORDER DEPENDENCY or DATA DEPENDENCY
│   │   ├── Does another test create/modify data it needs? → ORDER DEPENDENCY
│   │   └── Does it share a database/file/cache? → DATA DEPENDENCY
│   │
│   └── NO → Not order/data dependent. Continue below.
│
├── Does it fail more often in CI than locally?
│   ├── YES → TIMING or ENVIRONMENT
│   │   ├── Timeout errors? → TIMING (CI is slower)
│   │   ├── Connection errors? → ENVIRONMENT (network latency / service)
│   │   └── Resource errors (OOM, disk)? → ENVIRONMENT (resource contention)
│   │
│   └── NO → Same rate locally and CI. Continue below.
│
├── Does it fail at specific times?
│   ├── YES → TIME SENSITIVITY
│   │   ├── Near midnight? → Date boundary issue
│   │   ├── Near month/year end? → Calendar calculation
│   │   └── Specific hour? → Timezone issue
│   │
│   └── NO → Continue below.
│
└── Does it call external HTTP APIs?
    ├── YES → EXTERNAL SERVICE
    └── NO → TIMING (most likely — default classification)
        └── Investigate: what async operation is not being awaited?
```

## Environment-Aware Healing

Not all test failures are test problems. Some are environment problems.
Environment-aware healing distinguishes the two and adapts.

### Slow Backend vs True Test Failure

When an action fails, check backend health before blaming the test:

1. **Action fails** → Hit `/api/health`.
2. **Backend unhealthy (5xx or timeout)** → Retry with exponential backoff. Diagnose as `backend_down`. This is not a test bug.
3. **Backend healthy (2xx)** → This is a real test failure. Do not retry.

Return a structured diagnosis: `{ success: boolean; diagnosis: 'backend_down' | 'test_failure' | 'backend_slow_recovered' }`. This feeds flake classification — backend issues are environment issues, not test bugs.

### Resource Contention Detection

Before declaring a test failure in CI, check for resource contention:

- **API health:** Hit `/api/health`. If it takes > 5s (baseline < 1s), the backend is under pressure.
- **Diagnosis:** If either check fails, classify as an environment issue and annotate the test result. Do not count resource-contention failures toward flaky test rates.

## Data Healing

Test data expires, gets cleaned up, or becomes invalid. Data healing detects and regenerates stale test data.

### Common Data Failure Patterns

| Pattern | Signal | Fix |
|---------|--------|-----|
| Expired auth token | 401 response during test | Regenerate token in fixture |
| Deleted test record | 404 when accessing seeded data | Re-seed before test |
| Uniqueness violation | 409 or constraint error | Generate unique identifiers per run |
| Stale cache | Wrong data returned | Clear cache in setup |
| Exceeded quota | 429 or rate limit error | Reset quotas or use dedicated test account |

### Self-Healing Test Data Fixture Pattern

Build fixtures that verify data exists and regenerate if stale.

```python
# Pattern: verify → heal → use → cleanup
@pytest.fixture
def test_user(request, db_conn):
    # 1. Try to find existing test user by deterministic email
    # 2. Verify auth token is still valid (GET /api/me)
    # 3. If token expired → refresh it, mark as healed
    # 4. If user missing → create new one, mark as healed
    # 5. If healed → annotate for observability
    # 6. yield user → run the test
    # 7. Cleanup: delete test user (guaranteed even on failure)
```

**Key patterns:**

- Use per-test unique identifiers in emails/identifiers.
- Annotate test results when healing occurs, for observability.
- Always clean up in the fixture's teardown block, not in `afterEach` — fixtures guarantee cleanup on failure.

## Observable Repair Workflow

**Core guardrail:** Healing must be observable and reviewable. Every repair
follows this flow:

```
Failure Detected
  │
  ▼
Candidate Repair Generated
  │
  ▼
Confidence Score Computed (0.0 - 1.0)
  │
  ▼
Evidence Diff Produced (what changed, what was tried)
  │
  ▼
Approval Policy Applied
  │ ├── Score >= 0.9   → Auto-apply, log for batch review
  │ ├── Score 0.7-0.89 → Apply in quarantine, flag for individual review
  │ ├── Score 0.5-0.69 → Do NOT apply, open PR with evidence for review
  │ └── Score < 0.5    → Discard, manual investigation required
  │
  ▼
Intent Fidelity Check (does repaired test still test the same thing?)
  │
  ▼
Rollback if intent fidelity drops
```

### Confidence Scoring

Score each repair candidate on weighted dimensions (0.0-1.0):

| Dimension | Weight | Scoring |
|-----------|--------|---------|
| Match specificity | 0.30 | testId=1.0, role=0.9, text=0.7, context=0.5, CSS=0.3 |
| Element visible | 0.15 | 1.0 if visible, 0.0 if not |
| Same parent container | 0.15 | 1.0 if same container, 0.0 if different |
| Same element type | 0.15 | 1.0 if same tag+role, 0.0 if different |
| Text similarity | 0.15 | 0.0-1.0 (Levenshtein ratio of accessible name) |
| Attribute overlap | 0.10 | 0.0-1.0 (Jaccard of shared attributes) |

**Score thresholds** (half-open bands — 0.9 belongs to the auto-apply tier only):

- **>= 0.9** — Auto-apply, log for batch review.
- **0.7-0.89** — Apply in quarantine, flag for individual review.
- **0.5-0.69** — Do not apply; open a PR with evidence for review.
- **< 0.5** — Discard, manual investigation required.

### Repair Evidence

Every repair produces an evidence record containing: test file, test name,
failure type, original locator, candidate replacements (each with confidence,
evidence string, and intent-preserved flag), which candidate was selected,
timestamp, approval path, rollback trigger. Without the evidence, a healed test
asks reviewers to trust a JSON record; with it, the diff and the runtime are
both inspectable.

### Intent Fidelity Checking

After applying a repair, verify the test still exercises the same user intent:

- **Element type changed** (e.g. `button` → `a`) — intent NOT preserved, rollback.
- **Endpoint changed** (targets a different API path) — intent NOT preserved, rollback.
- **Same tag, role, and endpoint** — intent preserved, keep repair.

A repair that changes WHAT the test verifies (not just HOW it finds elements)
must be rolled back.

## Quarantine Management

Quarantine isolates flaky tests so they run but do not block CI. The essentials:

```python
# Tag the flaky test
pytest.mark.flaky
def test_intermittent_race_condition():
    # runs in CI but doesn't block merges
```

```yaml
# CI — separate jobs
pytest-stable:        # required for merge
  steps:
    - run: pytest -m "not flaky"

pytest-quarantine:    # non-blocking
  continue-on-error: true
  steps:
    - run: pytest -m "flaky"
```

### Quarantine Lifecycle

1. **DETECT** — Test identified as flaky (CI reporter or manual triage)
2. **TAG** — Add `@pytest.mark.flaky` with ticket link and date
3. **ISOLATE** — Quarantine project runs separately, does not block
4. **DIAGNOSE** — Follow the flaky test runbook (`references/flaky-test-runbook.md`)
5. **FIX** — Apply the fix pattern for the classified category
6. **VERIFY** — Run 50x, zero failures required
7. **RELEASE** — Remove `@pytest.mark.flaky` tag, add annotation documenting the fix

### Quarantine Hygiene Rules

- **Maximum quarantine age: 14 days.** After 14 days, fix it or delete it. Permanent quarantine is permanent rot.
- **Every quarantine entry has a ticket link.** No anonymous quarantines.
- **Weekly review.** Check the quarantine list every sprint. Aging quarantines get escalated.
- **Track quarantine size.** More than 5% of tests in quarantine signals a systemic problem requiring process change, not just test fixes.

## New Test Creation Workflow — Negative Assertion Verification

Mandatory gate when creating or substantially rewriting any test (new test function, new slice, or rewritten primary assertion). Applies during test authorship only — NOT during routine regression runs, which keep the existing no-retry configuration unchanged.

### Step 1 — 3× anti-flake stability pass

Run the new or rewritten test 3 consecutive times; every run must pass.
- pytest: `pytest <spec>::<test>` (run the command 3 consecutive times; use `pytest <spec>::<test> --repeat 3` only if a repeat plugin such as `pytest-repeat` is installed).
- If any of the 3 runs fails, diagnose and fix first; do not proceed to Step 2.

### Step 2 — Negative Assertion Verification (assertion sabotage check)

Temporarily invert or corrupt the test's primary assertion / expected contract, run the mutated test, and confirm it FAILS with a clear diagnostic that names the assertion or contract. If the mutated test still passes, the test is vacuous — it does not actually guard the contract. Fix the test, then repeat from Step 1.

Mutation examples:
- **pytest API contract:** assert the wrong status code (`response.status_code == 201` → `== 422`), a wrong persisted value (`assert row["title"] == "Wrong title"`), or invert an equality on the primary contract (`==` → `!=`).
- **pytest DB integrity:** invert a rejection expectation (e.g. `with pytest.raises(psycopg.errors.CheckViolation):` → assert no exception is raised, or assert a row-count "unchanged" check now expects a change).

Run the mutated test once. It must fail with a diagnostic naming the contract under test.

### Step 3 — Revert, final verification, zero-residual check

1. Revert the temporary mutation exactly, restoring the original assertion.
2. Run the unmutated test once more — it must pass.
3. Run `git diff` and confirm the working tree has no other stray changes, commented-out sabotage lines, or leftover temp files — zero residual mutations relative to the intended final state.
4. Only then open the PR.

## Anti-Patterns

### 1. Silent Selector Replacement
Replacing a broken locator with no logging, review, or confidence scoring. The repaired test may now verify a different element entirely. **Every repair must produce evidence.**

### 2. "Just Retry It" as a Fix
Retries are a detection mechanism, not a fix. A test that needs retry 2-of-3 will eventually fail 3-of-3 during your most critical release.

### 3. Disabling Flaky Tests Permanently
`pytest.mark.skip("flaky, will fix later")` — "later" never comes. Either quarantine with tracking or delete entirely. Skipped tests with no ticket are dead code.

### 4. Treating All Flakiness the Same
Timing issues and data dependencies need completely different fixes. Adding `time.sleep(5)` to a data-dependency problem makes the test slower and still flaky.

### 5. `time.sleep` as a Stability Fix
```python
# NEVER the right fix
time.sleep(5)

# Wait for the actual condition
assert response.status_code == 200  # after polling the real condition
```

### 6. Healing Without Observability
Auto-repair that produces no logs, evidence, or confidence scores. You cannot improve what you cannot measure, and you cannot trust what you cannot review.

### 7. Over-Engineering Healing Before Writing Stable Tests
Building a complex self-healing framework before adopting basic resilient patterns. Start with deterministic fixtures and proper waits. Add healing infrastructure only when data shows where breakage occurs.

### 8. No Quarantine Expiry
Tests sit in quarantine for months. Quarantine is a temporary state, not a permanent home. Enforce a 14-day maximum.

## Verification

1. **Reproduce the flake:** `pytest <spec> --repeat 20` — it must fail at least once before you trust any fix.
2. **After fixing, prove stability:** `pytest <spec> --repeat 50` — require 50/50 passes, in CI conditions too.
3. **Confirm quarantine routing:** `pytest -m "not flaky"` excludes `@pytest.mark.flaky` tests and `pytest -m "flaky"` runs only them.

## Done When

- Every flaky test is identified and categorized by root cause (timing, data dependency, environment, etc.).
- Each flaky test is quarantined or fixed — no test silently retried without a documented plan and ticket reference.
- The flaky-test-rate metric (% of tests passing on retry) is published to the CI dashboard and visible to the team.
- Every quarantine entry has a ticket reference and an expiry date <= 14 days out.

## Reference Files (in `references/`)

- **flaky-test-runbook.md** — Step-by-step triage of one flaky test, fix patterns per classified category, quarantine config and CI wiring.

## Related Skills

- **api-testing** — API contract tests whose stability this skill's healing patterns build on.
- **ci-cd-integration** — Pipeline configuration and quarantine job wiring referenced above; go there to quarantine a flaky test in CI.
- **qa-metrics** — Track flaky rate, mean-time-to-heal, quarantine size over time.
- **ai-bug-triage** — When flake investigation reveals a real app bug, hand the failure to the triage pipeline to classify and report it.
