# GitHub Actions Templates — CI/CD Integration (pytest + PostgreSQL 16)

## pytest workflow (`.github/workflows/ci.yml` — repo baseline)

Runs on every push/PR: Postgres 16 service container → install deps → init schema → start API → health smoke → `pytest --junitxml=test-results/junit.xml` → upload JUnit artifact.

```yaml
name: CI

on:
  push:
    branches: [main, feat/*]
  pull_request:
    branches: [main, feat/*]

jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    services:
      postgres:
        image: postgres:16
        env:
          POSTGRES_USER: postgres
          POSTGRES_PASSWORD: postgres
          POSTGRES_DB: personal_site_db
        options: >-
          --health-cmd "pg_isready -U postgres -d personal_site_db"
          --health-interval 5s
          --health-timeout 5s
          --health-retries 5
        ports:
          - 5432:5432

    env:
      DATABASE_URL: postgresql://postgres:postgres@localhost:5432/personal_site_db
      API_BASE_URL: http://localhost:8000
      PYTHONPATH: ${{ github.workspace }}

    steps:
      - uses: actions/checkout@v4

      - name: Set up Python 3.12
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"
          cache: pip

      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          pip install -r requirements.txt

      - name: Initialise database schema
        run: |
          python - <<'PY'
          import os
          from pathlib import Path
          from app.db import get_connection, init_schema
          workspace = Path(os.environ.get("GITHUB_WORKSPACE", Path.cwd()))
          with get_connection() as conn:
              init_schema(conn, workspace / "sql" / "schema.sql")
          print("Schema initialised successfully.")
          PY

      - name: Start API server
        run: |
          uvicorn app.main:app --host 0.0.0.0 --port 8000 > /tmp/api.log 2>&1 &
          echo $! > /tmp/api.pid
          for i in $(seq 1 30); do
            if curl -fsS "http://localhost:8000/health" > /dev/null; then break; fi
            sleep 1
          done

      - name: Smoke check health endpoint
        run: |
          curl -fsS "${API_BASE_URL}/health" | grep '"status":"healthy"'

      - name: Run pytest with JUnit XML
        run: |
          mkdir -p test-results
          pytest --junitxml=test-results/junit.xml

      - name: Upload JUnit test results
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: ps-junit-xml
          path: test-results/junit.xml
          retention-days: 30

      - name: Stop API server
        if: always()
        run: |
          if [ -f /tmp/api.pid ]; then kill "$(cat /tmp/api.pid)" 2>/dev/null || true; fi
```

## Nightly workflow (full suite + audit + flaky quarantine review)

```yaml
name: Nightly QA

on:
  schedule:
    - cron: '0 2 * * *'  # daily 02:00 UTC
  workflow_dispatch:

jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    services:
      postgres:
        image: postgres:16
        env:
          POSTGRES_USER: postgres
          POSTGRES_PASSWORD: postgres
          POSTGRES_DB: personal_site_db
        options: >-
          --health-cmd "pg_isready -U postgres -d personal_site_db"
        ports:
          - 5432:5432
    env:
      DATABASE_URL: postgresql://postgres:postgres@localhost:5432/personal_site_db
      API_BASE_URL: http://localhost:8000
    steps:
      - uses: actions/checkout@v4
      - name: Set up Python 3.12
        uses: actions/setup-python@v5
        with: { python-version: "3.12", cache: pip }
      - name: Install dependencies
        run: pip install -r requirements.txt
      - name: Initialise schema
        run: |
          python - <<'PY'
          import os
          from pathlib import Path
          from app.db import get_connection, init_schema
          with get_connection() as conn:
              init_schema(conn, Path(os.environ["GITHUB_WORKSPACE"]) / "sql" / "schema.sql")
          PY
      - name: Start API
        run: uvicorn app.main:app --host 0.0.0.0 --port 8000 > /tmp/api.log 2>&1 & echo $! > /tmp/api.pid
      - name: Run full pytest suite
        run: pytest --junitxml=test-results/junit.xml
      - name: Dependency audit
        run: pip audit --audit-level=high
      - name: Upload results
        if: always()
        uses: actions/upload-artifact@v4
        with: { name: nightly-junit, path: test-results/junit.xml, retention-days: 30 }
```

## Conditional execution

Only test what changed. Use `dorny/paths-filter@v3` to set outputs, then gate steps on them.

## Flaky test quarantine in CI

```yaml
pytest-stable:        # required for merge
  steps:
    - run: pytest -m "not flaky"

pytest-quarantine:    # non-blocking
  continue-on-error: true
  steps:
    - run: pytest -m "flaky"
```

Tag flaky tests at the source with `pytest.mark.flaky`. If a quarantined test passes 10 consecutive runs, remove the tag.

## Required status checks

Protect `main` in Settings → Branches → Branch protection rules: enable "Require status checks to pass before merging," add `pytest` as a required check, enable "Require branches to be up to date."

## OIDC keyless deploy

Don't store a long-lived `DEPLOY_TOKEN`. Use GitHub Actions OIDC to assume a cloud role for short-lived credentials:

```yaml
deploy:
  permissions:
    id-token: write
    contents: read
  steps:
    - uses: aws-actions/configure-aws-credentials@v6
      with:
        role-to-assume: arn:aws:iam::123456789012:role/gha-deploy
        aws-region: eu-central-1
    - run: ./deploy.sh production
```

## Anti-Patterns

- **Running all tests on every commit** — use the trigger-to-suite map.
- **No artifact storage** — upload JUnit XML on `if: ${{ !cancelled() }}`.
- **Retrying flaky tests without tracking them** — quarantine, track, fix the root cause.
- **Hardcoded secrets in workflow files** — use repo secrets or OIDC.
- **Ignoring job timeouts** — set `timeout-minutes` on every job.
