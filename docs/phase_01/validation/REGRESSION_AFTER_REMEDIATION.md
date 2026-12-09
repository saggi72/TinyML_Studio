# REGRESSION AFTER REMEDIATION

**Date:** 2026-12-08
**Baseline:** Phase 01 validation (103 tests) → after remediation (128 tests)

---

## 1. Commands and Actual Outputs

### Full suite

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
.venv\Scripts\python.exe -m pytest -q
```

```
128 passed in 3.81s
```

### Coverage

```powershell
.venv\Scripts\python.exe -m pytest -q --cov=tinyml --cov-report=term
```

```
TOTAL   2081   243   88%
128 passed in 53.11s
```

### Lint

```powershell
.venv\Scripts\python.exe -m ruff check src tests
```

```
All checks passed!
```

### Architecture + integration

```powershell
.venv\Scripts\python.exe -m pytest tests/architecture tests/integration -q
```

```
15 passed in 1.04s
```

### Independent functional verification

```powershell
.venv\Scripts\python.exe scripts\validate_phase01.py
```

```
INDEPENDENT FUNCTIONAL VERIFICATION: 15 PASS / 0 FAIL
EXIT: 0
```

## 2. Test Count Delta

| Suite | Before | After | Delta |
|---|---:|---:|---:|
| Unit — workflow | 11 | 23 | +12 |
| Unit — project config | 0 | 9 | +9 |
| Unit — project manager | 7 | 11 | +4 |
| All other suites | 85 | 85 | 0 |
| **Total** | **103** | **128** | **+25** |

## 3. Skipped / Failed

| Metric | Value |
|---|---:|
| Skipped | 0 |
| Failed | 0 |
| Errors | 0 |

No test was skipped or excluded to reach the pass count.

## 4. Behavior Compatibility

| Behavior | Before | After | Regression? |
|---|---|---|---|
| Valid workflow serialize/deserialize | Works | Works | No |
| Minimal workflow payload (no nodes/edges) | Loaded | Loaded (defaults) | No |
| Project create/open/save/close/rename | Works | Works | No |
| Project create writes `config/` dir | Empty dir | Contains `project_config.yaml` | No (additive) |
| App config load/save | Works | Works | No |
| Event bus, task manager, logging, DB | Works | Works | No |
| GUI launch/exit | Works | Works | No |

## 5. Conclusion

**Regression: PASS.** All 103 original tests still pass; 25 new tests cover the remediated
behavior. No existing behavior changed except the additive default project config file.
