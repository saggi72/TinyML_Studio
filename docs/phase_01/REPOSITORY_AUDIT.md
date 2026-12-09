# REPOSITORY AUDIT — TinyML Studio

**Date:** 2026-12-08
**Phase:** 01 – Core Application Architecture
**Auditor:** Implementation agent (STEP 1 of Master Implementation Prompt)

---

## 1. Repository State

| Item | Finding |
|---|---|
| Git repository | Initialized, **zero commits** (`master` branch, nothing committed yet) |
| Tracked/staged files | `.idea/*` (PyCharm project files), `main.py` (PyCharm sample script) |
| Untracked files | `docs/SPECIFICATION.md` (product specification v2.0, added previously) |
| Source code | **None.** `main.py` is the unmodified PyCharm template (`print_hi('PyCharm')`) |
| Tests | **None.** No `tests/` directory, no pytest configuration |
| Dependencies | **None declared.** No `pyproject.toml`, `requirements.txt`, `setup.py` |
| Virtual environment | `.venv/` — Python **3.12.3**, only `pip` installed |
| GUI code | **None** |
| Documentation | Only `docs/SPECIFICATION.md` |

## 2. Dependency Audit

`.venv` contained only `pip 23.2.1`. Installed for Phase 01:

- PyQt6, pydantic 2.14.4, PyYAML, SQLAlchemy 2.1.10, networkx 3.7
- pytest 9.2.0, pytest-qt, pytest-cov, ruff

No AI/ML frameworks (PyTorch, TensorFlow, ONNX, CUDA) were installed — per Phase 01 scope control.

## 3. Entry Point Audit

`main.py` is a PyCharm-generated sample. It has no relation to the product and no code depends on it.
**Decision:** replace it with a thin development launcher that delegates to `src/tinyml/main.py`.
No existing functionality is lost (there is none).

## 4. Existing Architecture

None. The repository is effectively greenfield. Therefore:

- No legacy code to preserve or refactor.
- No risk of breaking existing behavior.
- The structure from the Master Implementation Prompt (§6) can be created as specified,
  with one documented deviation (see §6 below).

## 5. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| `.idea/` files staged in git | Noise in repository history | Recommend committing a `.gitignore` that excludes `.idea/`; not auto-removed from index (user decision) |
| No commits yet | No baseline to diff against | First commit should be made by the user after Phase 01 review |
| Windows-only dev environment | Path handling bugs | Use `pathlib` everywhere; no hardcoded separators; user paths resolved via `%APPDATA%`/`~/.config` |
| PyQt6 offscreen testing | GUI tests may fail on CI without display | `QT_QPA_PLATFORM=offscreen` set in `tests/conftest.py` |

## 6. Documented Structural Deviations

1. **`adapters/deployment/` is not created.** The deployment adapter *registry* manages domain
   contracts (`DeploymentAdapter` and subclasses), so it lives in `domain/deployment/registry.py`.
   Creating an empty adapter package with no real adapter would violate the "no empty files" rule.
   Concrete deployment adapters arrive in Phase 09/10.
2. **`main.py` at repository root** becomes a launcher (adds `src/` to `sys.path`, calls
   `tinyml.main:main`). The real entry point is `src/tinyml/main.py`.
3. **`core/bootstrap.py` is the composition root** and is the only `core` module allowed to import
   infrastructure/application/adapters at runtime. This is enforced by an architecture test.

## 7. Conclusion

The repository is greenfield. Phase 01 will create the full foundation from scratch following the
approved architecture. No existing functionality needs preservation.
