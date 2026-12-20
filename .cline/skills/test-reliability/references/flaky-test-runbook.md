# Flaky Test Runbook — Test Reliability

## Step-by-step triage of one flaky test

### Step 1: Reproduce

Run the failing spec in isolation to confirm the flake:

```bash
pytest <spec>::<test> --repeat 20
```

It must fail at least once before you trust any fix. If it doesn't fail in isolation, suspect order/data dependency.

### Step 2: Isolate

Run alone vs with the full suite:
- Passes alone → ORDER DEPENDENCY or DATA DEPENDENCY
- Fails alone → continue below

### Step 3: Classify

Use the classification decision tree (in `SKILL.md`): Timing, Data dependency, Environment, Order dependency, Time sensitivity, External service.

### Step 4: Fix pattern by category

| Category | Fix pattern |
|----------|-------------|
| Timing | Wait for condition, not time; assert health before proceeding |
| Data dependency | Isolate per-test, fixture cleanup, unique identifiers per run |
| Environment | Mock externals, increase resources, check backend health first |
| Order dependency | Self-contained setup, deterministic cleanup |
| Time sensitivity | Mock clock, relative comparisons |
| External service | Mock external APIs |

### Step 5: Verify stability

After fixing, prove stability:

```bash
pytest <spec>::<test> --repeat 50
```

Require 50/50 passes, in CI conditions too.

### Step 6: Quarantine (if not fixable immediately)

Tag with `pytest.mark.flaky`, run in non-blocking CI job with `continue-on-error: true`, add ticket link and date. Maximum quarantine age: 14 days.

### Step 7: Release

Remove `@pytest.mark.flaky` tag, add annotation documenting the fix.

## Quarantine config and CI wiring

```python
pytest.mark.flaky
def test_intermittent_race_condition():
    # runs in CI but doesn't block merges
```

```yaml
pytest-stable:        # required for merge
  steps:
    - run: pytest -m "not flaky"

pytest-quarantine:    # non-blocking
  continue-on-error: true
  steps:
    - run: pytest -m "flaky"
```

## Anti-Patterns in triage

- **Retries without tracking** — `retries: 3` hides flakiness; report is green but race condition persists.
- **`pytest.mark.skip("flaky")`** — "later" never comes; quarantine with tracking or delete.
- **Treating all flakiness the same** — timing and data dependencies need different fixes.
- **No quarantine expiry** — 14-day maximum; permanent quarantine is permanent rot.
