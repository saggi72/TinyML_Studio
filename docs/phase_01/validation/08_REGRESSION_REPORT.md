# 08 — REGRESSION REPORT (Validation Stage 7)

**Date:** 2026-12-08

---

## 1. Baseline

The repository had **zero commits** before Phase 01. There is no prior revision to diff
against. The only pre-existing file was `main.py` (PyCharm sample script).

## 2. Pre-existing Functionality

| Item | Before Phase 01 | After Phase 01 | Regression? |
|---|---|---|---|
| `main.py` | PyCharm sample (`print_hi`) | Launcher → `tinyml.main:main` | No — sample had no product function |
| Tests | None | 103 tests | N/A |
| Dependencies | None declared | Declared in `pyproject.toml` | N/A |
| Configuration | None | ConfigManager | N/A |
| Projects | None | ProjectManager | N/A |

## 3. Regression Test Execution

Full suite re-run after all changes:

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
.venv\Scripts\python.exe -m pytest -q
```

**Result: 103 passed, 0 failed, 0 skipped.**

## 4. Old Configuration / Project Compatibility

No old configuration or project files existed before Phase 01, so there is nothing to
migrate or break.

## 5. Findings

| ID | Finding | Severity |
|---|---|---|
| RG-01 | No git baseline commit — regression diff impossible | INFO |
| RG-02 | `main.py` replaced (sample script, no product function lost) | INFO |

## 6. Conclusion

**Regression: PASS (no baseline).** No pre-existing functionality was broken because none
existed. The full suite passes after all Phase 01 changes.
