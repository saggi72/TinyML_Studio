# REMEDIATION REPORT — Phase 01 Final

**Date:** 2026-12-08
**Scope:** DEF-02 (workflow schema validation), DEF-01 (project configuration)
**Mode:** Authorized remediation following the Phase 01 validation gate

---

## DEF-02 — Workflow Schema Validation

| Field | Value |
|---|---|
| Original defect ID | DEF-02 (MEDIUM) |
| Root cause | `Workflow.from_dict()` accepted any `schema_version` and used bare `data["key"]` access, so malformed input surfaced as raw `KeyError`/`ValueError` instead of domain errors. No required-field validation for nodes/edges/ports. |
| Changed files | `src/tinyml/domain/workflow/graph.py`, `tests/unit/test_workflow.py` |
| Fix description | Added `SUPPORTED_WORKFLOW_SCHEMA_VERSIONS = (1,)` and domain-level validation helpers (`_require_mapping`, `_require_non_empty_str`, `_optional_str`). `Workflow.from_dict` now validates: root is a mapping, schema version is an integer within supported versions, `nodes`/`edges` are lists, `workflow_id` is a non-empty string when present. `WorkflowNode.from_dict` validates `node_id`/`node_type` non-empty, ports are lists, configuration is a mapping. `WorkflowEdge.from_dict` validates all four endpoint fields. `WorkflowPort.from_dict` validates `name` and rejects unknown `data_type` values with the allowed list in context. All failures raise `WorkflowError` with codes `WORKFLOW_INVALID` or `WORKFLOW_SCHEMA_UNSUPPORTED`. No GUI dependency introduced (domain imports only `tinyml.core.exceptions`). |
| Tests executed | `pytest tests/unit/test_workflow.py -q` |
| Actual result | **23 passed** (11 pre-existing + 12 new) |
| New tests | missing node_id, missing node_type, missing edge field, unsupported schema version, non-integer schema version, invalid port data type, non-list ports, non-mapping configuration, non-mapping root, deserialize unsupported version, deserialize invalid node, backward-compatible minimal payload |
| Remaining limitations | Only schema version 1 is supported; a migration path must be added when version 2 is introduced. `WorkflowService.load` still runs graph validation after deserialization (unchanged behavior). |

## DEF-01 — Project Configuration

| Field | Value |
|---|---|
| Original defect ID | DEF-01 (MEDIUM) |
| Root cause | Only application-level `AppConfig` existed. The specification requires project-scoped configuration; the project `config/` directory was created but never used. |
| Changed files | `src/tinyml/infrastructure/config/schema.py`, `src/tinyml/infrastructure/config/project_config_manager.py` (new), `src/tinyml/infrastructure/config/__init__.py`, `src/tinyml/application/project/project_manager.py`, `tests/unit/test_project_config.py` (new), `tests/unit/test_project_manager.py` |
| Fix description | Added `ProjectConfig` pydantic model (schema_version, default_target_id, default_runtime, notes) with `PROJECT_CONFIG_SCHEMA_VERSION = 1`. Added `ProjectConfigManager` mirroring the application `ConfigManager` rules: YAML preferred, JSON fallback, validated defaults when absent, atomic save, no overwrite on parse failure, unsupported schema version rejected. `ProjectManager.create` now writes a default `project_config.yaml`; new `ProjectManager.load_config()` / `save_config()` use cases expose project-scoped configuration. Dataset metadata was deliberately **not** merged into this schema — it remains an independent Phase 02 domain concept. |
| Tests executed | `pytest tests/unit/test_project_config.py tests/unit/test_project_manager.py -q` |
| Actual result | **20 passed** (9 new project-config tests + 4 new project-manager tests + 7 pre-existing) |
| Remaining limitations | User-level and plugin-level configuration scopes remain unimplemented (not required for Phase 02). No migration runner for project config versions. |

## Regression After Remediation

| Command | Result |
|---|---|
| `pytest -q` (full suite) | **128 passed**, 0 failed, 0 skipped |
| `pytest --cov=tinyml` | 88% coverage (2081 statements) |
| `ruff check src tests` | All checks passed |
| `pytest tests/architecture tests/integration -q` | 15 passed |
| `scripts/validate_phase01.py` | 15/15 independent checks PASS |

Test count grew from 103 → 128 (+25: 12 workflow, 9 project config, 4 project manager).

## Git Baseline

| Item | Status |
|---|---|
| `.idea/` unstaged | Done (`git rm -r --cached .idea`) — files preserved on disk |
| `.gitignore` covers `.idea/` | Yes |
| Baseline commit | **Not created** — only the old `main.py` was staged; the Phase 01 content is untracked. Per commit workflow, staging was not performed automatically. Manual commands provided in the final report. |

## MyPy

| Item | Status |
|---|---|
| Installed | No |
| Result | **NOT_VERIFIED** (optional, non-blocking for Phase 02) |
