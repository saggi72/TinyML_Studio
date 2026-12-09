# PHASE 02 — M04 IMPORT STATE MACHINE

**Date:** 2026-12-08
**Scope:** ImportStatus transitions, progress and cancellation semantics

---

## 1. States

| State | Meaning |
|---|---|
| `PENDING` | Job created, not started |
| `INSPECTING` | Validating request, inspecting sources, detecting formats, resolving adapters |
| `READY` | Dataset prepared, staging created |
| `IMPORTING` | Reading sources, staging artifacts, verifying |
| `COMMITTING` | Persisting metadata, promoting artifacts, finalizing |
| `COMPLETED` | Terminal — dataset/version persisted and finalized |
| `FAILED` | Terminal — error recorded, cleanup done |
| `CANCELLING` | Cancellation accepted, cleanup in progress |
| `CANCELLED` | Terminal — cancellation and cleanup complete |

## 2. Allowed Transitions

```
PENDING     -> INSPECTING | CANCELLING | FAILED
INSPECTING  -> READY | FAILED | CANCELLING
READY       -> IMPORTING | FAILED | CANCELLING
IMPORTING   -> COMMITTING | FAILED | CANCELLING
COMMITTING  -> COMPLETED | FAILED
CANCELLING  -> CANCELLED | FAILED
COMPLETED   -> (none)
FAILED      -> (none)
CANCELLED   -> (none)
```

Terminal states cannot transition; a terminal job never restarts implicitly.

## 3. Stage → Status Mapping

| Stage | Status entered |
|---|---|
| REQUEST_VALIDATION | INSPECTING |
| SOURCE_INSPECTION | INSPECTING |
| FORMAT_DETECTION | INSPECTING |
| ADAPTER_RESOLUTION | INSPECTING |
| DATASET_PREPARATION | READY |
| IMPORT_EXECUTION | IMPORTING |
| ARTIFACT_VERIFICATION | IMPORTING |
| METADATA_COMMIT | COMMITTING |
| STORAGE_FINALIZATION | COMMITTING |
| COMPLETION | COMMITTING (then COMPLETED) |

## 4. Progress

- Range 0–100, monotonic (decreases are ignored).
- 100 is reserved for COMPLETED; any earlier request is clamped to 99.
- Values come from completed stage boundaries, not estimates.
- `current_stage` is updated with each progress report.

## 5. Cancellation

- Cooperative: checked at stage boundaries and between reader batches.
- Accepted in PENDING, INSPECTING, READY, IMPORTING → state becomes CANCELLING.
- **Not accepted in COMMITTING** — critical filesystem/database consistency operations are
  not interrupted arbitrarily. `request_cancellation()` returns `False`.
- Not accepted in terminal states.
- CANCELLED is produced only after cleanup completes.

## 6. Terminal Ordering Guarantee

Cleanup always runs **before** the job becomes terminal. This prevents observers from
seeing FAILED/CANCELLED while staging still exists. (This ordering was a defect found and
fixed during M04 testing.)
