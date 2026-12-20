# Plan Documents — Test Planning (copy-paste templates)

## Sprint Test Plan (1-Page)

**Sprint:** ____ | **Dates:** ____ | **Owner:** ____

**Scope table:**

| Feature | New/Changed/Unchanged | In scope this sprint? |
|---------|----------------------|----------------------|

**Coverage summary:** ____ tests mapped to ____ requirements (GAP rows: ____, each with accept/defer note)

**Effort budget:** planned ____% (target 70-80%), buffer ____% (20-30% named line)

**Entry criteria:** code-complete on staging + existing suite green + test data seeded

**Exit criteria:** every HIGH-risk area covered + no open P0/P1 + zero unexplained GAP rows

**Plan risks:** ____

## Release Test Plan

Aggregates sprint plans and adds release-specific concerns: full regression, perf benchmark, security scan, smoke test, plus go/no-go criteria. The go/no-go *decision* itself belongs to `release-readiness`.

## Feature Coverage Matrix

| Feature | Scenario | Priority | Test Type | Location (test file::function) | Status |
|---------|----------|----------|-----------|-------------------------------|--------|

## Test Estimation Worksheet

| Test Type | Count | Write Time/unit | Total Write | Execute Time/unit | Total Execute | Maintenance/qtr |
|-----------|-------|-----------------|-------------|-------------------|---------------|-----------------|
| API + DB integration | | 2-3 hr | | 30s-2 min | | 30 min |
| Manual test case | | 0.25 hr | | 5-15 min | | 10 min |

**Summary:** total write ____, total execute ____, capacity utilization ____% (target 70-80%), buffer ____.
