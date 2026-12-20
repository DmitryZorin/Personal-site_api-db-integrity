---
name: ci-cd-integration
description: >-
  Design CI/CD pipelines that run test suites. GitHub Actions workflows,
  artifact management, flaky-test quarantine, test-result publishing, and
  quality gates for pytest + PostgreSQL 16. Use when: "CI/CD," "GitHub Actions,"
  "pipeline," "test in CI." Not for: per-test flaky healing at runtime — use
  test-reliability; go/no-go release decisions and smoke-test checklists — use
  release-readiness; test-result dashboards and trend reporting — use qa-metrics.
  Related: api-testing, qa-metrics, test-reliability, coverage-analysis,
  release-readiness.
license: MIT
metadata:
  author: kindlmann
  version: "2.0"
  category: infrastructure
---

<objective>
A green pipeline that retries flaky tests three times hides the race condition
until it ships. This skill produces CI/CD pipelines that run the right tests at
the right trigger, store traces and reports as evidence, quarantine flaky tests
instead of masking them, and gate merges on real pass/fail numbers. Use this
skill when the question is about running tests in a pipeline, not writing them.
</objective>

## Discovery Questions

Check `.agents/qa-project-context.md` first — if it exists, use it and skip anything already answered there (especially `team_maturity` and existing CI conventions). Then:

1. **Which CI platform?** GitHub Actions (this repo).
2. **What test types need to run?** API integration + DB integrity (pytest) — each has different resource and timing needs.
3. **What is the current CI duration?** Under 10 minutes means parallelism is optional; over 10 minutes means sharding is mandatory.
4. **What triggers should run which tests?** Not every push needs the full suite — map triggers to suites before writing YAML.

### Calibrate to team maturity

Set `team_maturity` in `.agents/qa-project-context.md`; pick the matching pipeline shape:

- **startup** — one job: schema init, API smoke, pytest with JUnit XML on push/PR. Fast feedback over completeness.
- **growing** — separate jobs for API persistence and DB integrity. Parallelization, artifact uploads, result publishing.
- **established** — full matrix: sharded suites, multi-environment promotion gates, perf and security scans, deploy-gated checks.

## Core Principles

1. **Fast feedback: right tests at the right time.** Integration tests on every push (under 5 min). Full suite on merge and nightly.
2. **Artifacts are evidence.** Every run stores JUnit XML, logs, and reports. Without artifacts, a CI failure is an undebuggable "reproduce locally" cycle.
3. **Flaky tests need quarantine, not retries.** Retrying hides the problem — the test passes on retry, the report is green, the race condition persists. Move flaky tests to a non-blocking job, track them, fix the root cause.
4. **Quality gates get stricter toward production.** Define what must pass at each stage; PR gate is fast and cheap, deploy gate is comprehensive.
5. **No hard-coded secrets in workflow files.** Use repo secrets (`${{ secrets.X }}`) or GitHub Actions variables — prefer OIDC keyless auth over long-lived deploy tokens.

## Pipeline Architecture

```
Push to branch:   schema init → API smoke → pytest (JUnit XML) → upload artifact
PR opened:        + full suite → merge report
Merge to main:    full suite → deploy-gated checks
Nightly (cron):   full suite + dependency audit + flaky quarantine review
```

### What runs when

| Trigger | Tests | Max duration |
|---------|-------|--------------|
| Push to branch | schema init, API smoke, pytest | 5 min |
| PR opened/updated | + full pytest suite | 10 min |
| Merge to main | full pytest suite, security scan | 15 min |
| Nightly schedule | full suite, `pip audit`, flaky quarantine review | 30 min |

## GitHub Actions

For complete copy-paste workflow files, see `references/github-actions-templates.md`.

### Action versions (June 2026)

Pin to the current major and let Dependabot bump them.

| Action | Current major | Notes |
|--------|---------------|-------|
| `actions/checkout` | `@v4` | |
| `actions/setup-python` | `@v5` | use `cache: pip` to be explicit |
| `actions/cache` | `@v5` | new cache service v2 backend |
| `actions/upload-artifact` | `@v4` | v4 can upload unzipped |

For supply-chain-sensitive pipelines, pin third-party actions to a full-length commit SHA with a version comment, and let Dependabot update the SHA. First-party `actions/*` are lower risk; tags are acceptable there.

### Key concepts

**Concurrency groups** cancel wasted runs when a branch gets multiple pushes:

```yaml
concurrency:
  group: tests-${{ github.ref }}
  cancel-in-progress: true
```

**Artifacts** for reports and traces — see `references/github-actions-templates.md` (pytest workflow). Upload artifacts on `if: ${{ !cancelled() }}` with an explicit `retention-days`.

### Required status checks

Protect `main` in Settings → Branches → Branch protection rules: enable "Require status checks to pass before merging," add `pytest` (and any shards) as required checks, and enable "Require branches to be up to date."

## Advanced Patterns

### Test result publishing to PR comments

```yaml
- name: Publish test results
  uses: dorny/test-reporter@v3
  if: ${{ !cancelled() }}
  with:
    name: Test Results
    path: test-results/junit.xml
    reporter: junit
```

### Conditional test execution

Only test what changed. Use `dorny/paths-filter@v3` to set outputs, then gate steps on them — see `references/github-actions-templates.md` (Conditional execution).

### Flaky test quarantine

Separate flaky tests into a non-blocking job so they run in CI but don't block merges:

```yaml
pytest-stable:        # required for merge
  steps:
    - run: pytest -m "not flaky"

pytest-quarantine:    # non-blocking
  continue-on-error: true
  steps:
    - run: pytest -m "flaky"
```

Tag flaky tests at the source so the expression splits them:

```python
pytest.mark.flaky
def test_sometimes_fails_due_to_race_condition():
    # runs in CI but doesn't block merges
```

If a quarantined test passes 10 consecutive runs, remove the `@pytest.mark.flaky` tag. For runtime self-healing of a single flaky test, use `test-reliability`.

### Cache strategies

| Layer | Path | Cache key |
|-------|------|-----------|
| pip modules | (handled by `setup-python` `cache: pip`) | automatic |
| pytest cache | `.pytest_cache` | `pytest-{hash(pytest.ini)}` |

Use `actions/cache@v5` for layers; add `restore-keys` on build caches for partial matches.

### OIDC keyless deploy

Don't store a long-lived `DEPLOY_TOKEN`. Use GitHub Actions OIDC to assume a cloud role for short-lived credentials — nothing static to leak or rotate:

```yaml
deploy:
  permissions:
    id-token: write   # request the OIDC JWT
    contents: read
  steps:
    - uses: aws-actions/configure-aws-credentials@v6
      with:
        role-to-assume: arn:aws:iam::123456789012:role/gha-deploy
        aws-region: eu-central-1
    - run: ./deploy.sh production   # uses short-lived STS creds, no static secret
```

### Slack/Teams notification on failure

Use `slackapi/slack-github-action@v2` with `webhook-type: incoming-webhook`, gated on `if: failure() && github.ref == 'refs/heads/main'` so only main-branch failures notify.

## Quality Gates

| Gate | When | Required checks | Blocking? |
|------|------|-----------------|-----------|
| **PR Gate** | PR opened/updated | schema init, API smoke, pytest | Yes |
| **Merge Gate** | Before merge to main | + full pytest suite | Yes |
| **Deploy Gate** | Before production deploy | + full suite, security scan | Yes |
| **Nightly Gate** | Scheduled daily | full suite, `pip audit`, flaky quarantine | Alert only |

### PR Gate (under 5 minutes)
Schema initialization → API smoke check → `pytest` exits non-zero on failure.

### Merge Gate (under 10 minutes)
PR Gate + full pytest suite. Configure as required status checks in branch protection.

### Nightly Gate (up to 30 minutes)
Full pytest suite, `pip audit --audit-level=high` (fails on high/critical advisories), flaky quarantine review.

## Anti-Patterns

### 1. Running all tests on every commit
A long full suite on every push destroys velocity. Use the trigger-to-suite map: fast tests on push, comprehensive on PR and merge.

### 2. No artifact storage
Without traces, screenshots, and logs, every CI failure becomes a "reproduce locally" cycle that wastes hours. Upload artifacts on `if: ${{ !cancelled() }}`.

### 3. Retrying flaky tests without tracking them
`retries: 3` hides flakiness — the report is green but the race condition persists. Quarantine, track, fix the root cause.

### 4. CI-only failures without local reproduction
If a test only fails in CI, document why (timezone, missing env var) and add a script that replicates CI locally — don't pin a stale image.

### 5. Shared state between CI jobs
Jobs that read files from sibling jobs without artifacts or `needs`. Each job starts fresh; pass data via `upload-artifact`/`download-artifact`.

### 6. No concurrency controls
Multiple runs for the same branch waste runners. Always use a concurrency group with `cancel-in-progress: true`.

### 7. Hardcoded secrets in workflow files
Never put tokens, passwords, or keys in YAML. Use repo secrets (`${{ secrets.X }}`) or GitLab CI/CD variables — and prefer OIDC keyless auth over any long-lived deploy token.

### 8. Ignoring job timeouts
A stuck test can hold a runner for hours. Set `timeout-minutes` on every job.

## Verification

1. **Lint the workflow syntax** — `actionlint .github/workflows/*.yml` catches expression, `needs`, and shell-quoting errors before they fail at runtime. Run actionlint as a job too.
2. **Dry-run a job locally** — `act -j pytest` runs the job in a container so you can iterate without pushing.
3. **Confirm required checks appear** — push to a throwaway branch, open a draft PR, and verify the expected check runs (`pytest`) shows up and fails when a test is broken.
4. **Verify artifacts** — download the run's artifacts from the Actions UI (or `gh run download <id>`) and confirm `test-results/junit.xml` is present.

## Done When

- A trigger map exists: push runs schema init + API smoke + pytest only; the PR workflow gates the full suite behind `if: github.event_name == 'pull_request'`.
- `actionlint .github/workflows/*.yml` exits 0.
- A non-blocking quarantine job runs flaky tests with `continue-on-error: true`; the stable job runs non-flaky tests and is in the required checks list.
- Test artifacts (JUnit XML) upload on `if: ${{ !cancelled() }}` with an explicit `retention-days`.
- Concurrency groups with `cancel-in-progress: true` are set on the PR/test workflows.
- Branch protection lists `pytest` as a required status check.
- No long-lived deploy token in YAML — deploy uses OIDC or a secrets-store reference.

## Reference Files (in `references/`)

- **github-actions-templates.md** — copy-paste pytest workflow, full pipeline, nightly (audit + flaky quarantine), PR quality-gate workflows, plus conditional execution and local-repro snippets.

## Related Skills

- **api-testing** — writing the API contract tests whose CI execution this pipeline drives.
- **database-testing** — DB integrity checks whose CI execution this pipeline drives.
- **test-reliability** — runtime self-healing of one flaky test; go there to fix a flaky test, come here to quarantine it in CI.
- **qa-metrics** — turning the JUnit artifacts this pipeline produces into dashboards and flakiness trends.
- **release-readiness** — the human go/no-go decision and release checklist that consumes these gate results; this skill builds the gates, that one decides on them.
- **coverage-analysis** — finding coverage gaps and setting thresholds this skill's PR gate enforces.
