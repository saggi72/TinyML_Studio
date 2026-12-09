# PHASE 02 — M04 RECOVERY DESIGN

**Date:** 2026-12-08
**Scope:** Staging strategy, failure boundaries, recovery inspection

---

## 1. The Atomicity Problem

SQLite and the filesystem do not share one atomic transaction. An import touches both:

- Database: dataset row, version row, current-version pointer.
- Filesystem: staged artifacts, final version directory.

M04 does **not** claim cross-store atomicity. Instead it uses a recoverable staging
strategy with explicit finalization.

## 2. Staging Flow

```
1. Create workspace:  <project>/datasets/.staging/<import_id>/artifacts/
2. Copy sources       (originals are never moved or modified)
3. Exercise readers   (failures surface before any metadata write)
4. Compute checksums
5. Verify artifacts
6. Persist dataset row (if new) and version row (not yet current)
7. Move artifacts     -> <project>/datasets/<dataset_id>/versions/vNNNN/source/
8. set_current_version (finalization)
9. Remove staging
10. Mark job COMPLETED
```

## 3. Failure Boundaries

| Boundary | State after failure | Recovery record |
|---|---|---|
| Before staging | FAILED | No (nothing persisted) |
| During staging | FAILED | No (nothing persisted) |
| After artifact verification | FAILED | No (nothing persisted) |
| During metadata commit | FAILED | No (version row not persisted) |
| During filesystem promotion | FAILED | Yes (version row exists) |
| During finalization | FAILED | Yes (version row exists, not current) |
| During cleanup | FAILED | Depends on prior stage |

A failure never produces COMPLETED. This is verified by
`test_failure_never_reports_completed`.

## 4. Recovery Record

Written to `<project>/datasets/.recovery/<import_id>.json`:

| Field | Meaning |
|---|---|
| `import_id`, `project_id` | Identity |
| `dataset_id`, `version_id`, `version_number` | Persisted records, if any |
| `staging_path` | Workspace location |
| `stage` | Stage that failed |
| `recoverable` | `True` when a version row exists |
| `reason` | Error message |

## 5. Recovery Inspection

`ImportService.inspect_recovery(project_path)` returns:

- All recovery records in `.recovery/`.
- Leftover staging workspaces not covered by a record.

`ImportService.discard_recovery(project_path, import_id)` removes a record and its
staging workspace.

## 6. Cleanup Rules

- Cleanup runs before the job becomes terminal.
- Cleanup failure is logged and never masks the original error
  (`test_cleanup_failure_does_not_mask_original_error`).
- Original source files are never deleted.

## 7. Known Limitations

- No automatic recovery action (finish or roll back) — inspection and discard only.
- Job state is in memory; only dataset/version metadata survives a restart.
- A version row left by a failed finalization is not the current version, so it is
  detectable but requires an explicit recovery step in a later milestone.
