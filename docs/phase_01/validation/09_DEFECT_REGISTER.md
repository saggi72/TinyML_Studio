# 09 — DEFECT REGISTER (Validation Stage 9)

**Date:** 2026-12-08
**Note:** This is a validation-only pass. No defects were fixed during validation.
Remediation is proposed separately.

---

## Severity Summary

| Severity | Count |
|---|---:|
| CRITICAL | 0 |
| HIGH | 0 |
| MEDIUM | 2 |
| LOW | 6 |
| INFO | 4 |

---

## MEDIUM

### DEF-01 — Configuration Manager missing config variants

| Field | Value |
|---|---|
| Severity | MEDIUM |
| Module | P01-04 Configuration Manager |
| Root cause | Only `AppConfig` implemented; spec requires User Config, Project Config, Plugin Config |
| Reproduction | Inspect `AppConfig.model_fields` → only `logging`, `ui`, `task_max_threads`, `schema_version` |
| Expected | Separate user/project/plugin configuration scopes |
| Actual | Single application config only |
| Evidence | Gap probe: `Has project config: False`, `Has plugin config: False` |
| Proposed fix | Add `UserConfig`, `ProjectConfig`, `PluginConfig` models and scoped loaders |
| Verification | Not verified (not remediated) |
| Blocks Phase 02? | No — Phase 02 can add project config alongside dataset work |

### DEF-02 — Workflow schema version not validated on load

| Field | Value |
|---|---|
| Severity | MEDIUM |
| Module | P01-10 Workflow Graph Foundation |
| Root cause | `Workflow.from_dict` accepts any `schema_version` |
| Reproduction | Deserialize `{"schema_version": 999, ...}` → accepted, version=999 |
| Expected | Reject unsupported schema versions (like project/config do) |
| Actual | Silently accepted |
| Evidence | `V03-22` probe: "Workflow schema 999: accepted" |
| Proposed fix | Add version check in `Workflow.from_dict` or `WorkflowService.load` |
| Verification | Not verified |
| Blocks Phase 02? | No — but should be fixed before workflow persistence is used |

---

## LOW

### DEF-03 — No duplicate project ID detection

| Field | Value |
|---|---|
| Severity | LOW |
| Module | P01-03 Project Manager |
| Root cause | Repository does not scan for existing `project_id` values |
| Reproduction | Create two projects with the same `project_id` (manually crafted JSON) |
| Expected | Reject duplicate project IDs |
| Actual | Accepted |
| Evidence | Gap probe: `Duplicate project_id check in repo: False` |
| Proposed fix | Maintain a project index (DB or directory scan) |
| Blocks Phase 02? | No |

### DEF-04 — Workflow has no remove_node / remove_edge

| Field | Value |
|---|---|
| Severity | LOW |
| Module | P01-10 Workflow Graph Foundation |
| Root cause | Only `add_node` / `add_edge` implemented |
| Reproduction | `hasattr(Workflow, 'remove_node')` → False |
| Expected | Remove operations for graph editing |
| Actual | Missing |
| Evidence | Gap probe: Workflow methods list |
| Proposed fix | Add `remove_node` (and cascade edges) and `remove_edge` |
| Blocks Phase 02? | No — needed for Workflow Designer (later phase) |

### DEF-05 — Plugin capability query missing

| Field | Value |
|---|---|
| Severity | LOW |
| Module | P01-09 Plugin Foundation |
| Root cause | Capabilities stored but no query method |
| Reproduction | `hasattr(PluginRegistry, 'find_by_capability')` → False |
| Expected | Query plugins by capability |
| Actual | Missing |
| Evidence | Gap probe |
| Proposed fix | Add `find_by_capability(capability)` |
| Blocks Phase 02? | No |

### DEF-06 — No process worker abstraction

| Field | Value |
|---|---|
| Severity | LOW |
| Module | P01-07 Task Manager |
| Root cause | Only `QThreadPool` (thread) workers implemented |
| Reproduction | Inspect `core/tasks/` → no process worker |
| Expected | Process worker abstraction for CPU-intensive work |
| Actual | Deferred (spec says "ở phase sau") |
| Evidence | Code inspection |
| Proposed fix | Add process worker in a later phase |
| Blocks Phase 02? | No — explicitly deferred |

### DEF-07 — Hardware profile unknown fields silently ignored

| Field | Value |
|---|---|
| Severity | LOW |
| Module | P01-11 Hardware Target Profile |
| Root cause | `HardwareProfile.from_dict` reads known keys only |
| Reproduction | Add `unknown_field_xyz` to profile → accepted silently |
| Expected | Optionally reject unknown fields (strict mode) |
| Actual | Ignored |
| Evidence | `V03-05` probe |
| Proposed fix | Add strict validation mode |
| Blocks Phase 02? | No |

### DEF-08 — Deployment language validation delegated to adapters

| Field | Value |
|---|---|
| Severity | LOW |
| Module | P01-12 Deployment Interface |
| Root cause | Registry does not validate `language` against mode |
| Reproduction | `NATIVE_SOURCE` request with no language → `NOT_IMPLEMENTED` (not a validation error) |
| Expected | Validate language/mode combination at registry level |
| Actual | Delegated to (nonexistent) adapters |
| Evidence | `V03-06` probe |
| Proposed fix | Add request validation in registry |
| Blocks Phase 02? | No |

---

## INFO

| ID | Finding |
|---|---|
| INFO-01 | `.idea/` files staged in git index |
| INFO-02 | Zero commits — no baseline revision |
| INFO-03 | MyPy not configured |
| INFO-04 | DatasetReference / ModelReference lack serialization |

---

## Defect Closure Policy

No defect was closed by adding `try/except`. All findings are documented with root cause
and proposed fix. Remediation requires a separate, explicitly assigned task.
