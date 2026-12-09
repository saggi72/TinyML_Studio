# ADP-M02 — VALIDATION REPORT

**Date:** 2026-12-09
**Scope:** Model Artifact & Deployment Contract

---

## 1. Test Results

| Suite | File | Count | Result |
|---|---|---|---|
| Domain | `tests/unit/test_model_artifact_domain.py` | 35 | PASS |
| Storage | `tests/integration/test_model_artifact_storage.py` | 20 | PASS |
| Inspector | `tests/unit/test_model_inspectors.py` | 15 | PASS |
| Contract validation | `tests/unit/test_contract_validation.py` | 13 | PASS |
| Integration workflow | `tests/integration/test_model_artifact_workflow.py` | 28 | PASS |
| **ADP-M02 total** | | **111** | **PASS** |

## 2. Full Suite

```
pytest -q                      -> 479 passed, 1 skipped in 22.59s
pytest --cov=tinyml            -> 88% (6259 statements)
ruff check src tests           -> All checks passed
pytest tests/architecture -q   -> 4 passed
```

The single skip is a POSIX-only permission test (`NOT_APPLICABLE` on Windows).

## 3. Regression

Phase 01 (128), Phase 02 M01–M04 (170) and ADP-M01 (74) tests all still pass.
Test count: 368 → 479 (+111).

## 4. Quality Gates

| Gate | Result |
|---|---|
| Model artifact has identity and version | PASS |
| Artifact content has checksum | PASS (SHA-256) |
| No silent overwrite | PASS (`MODEL_STORAGE_EXISTS`) |
| Input/output schema managed | PASS |
| Preprocessing contract has full parameters | PASS (`REQUIRED_PARAMETERS`) |
| Inspector adapter contract | PASS |
| Unsupported format does not crash | PASS (`MODEL_INSPECTOR_NOT_FOUND`) |
| Missing dependency reported accurately | PASS (`DEPENDENCY_MISSING`) |
| Deployment contract schema stable | PASS |
| No COMPATIBLE without analysis | PASS (`MODEL_COMPATIBILITY_NOT_COMPUTED`) |
| Model version has lineage | PASS |
| Import does not execute code | PASS |
| Existing artifact storage reused | PASS (`compute_checksum`, `atomic_write_json`) |
| Migration safe | PASS (migration 4, idempotent, backup) |
| Phase 01 / Phase 02 / ADP-M01 not broken | PASS |
| Unit + integration tests | PASS |
| Ruff | PASS |
| Architecture tests | PASS |

## 5. Evidence Levels

| Level | Status |
|---|---|
| IMPLEMENTED | PASS |
| UNIT_TESTED | PASS |
| INTEGRATION_TESTED | PASS |
| BUILD_VERIFIED | NOT_APPLICABLE (no firmware build) |
| HARDWARE_VERIFIED | NOT_APPLICABLE (no hardware) |

## 6. Security Checks

| Check | Result |
|---|---|
| SHA-256 checksum | PASS |
| File size validation | PASS |
| Artifact path validation | PASS (traversal rejected) |
| Safe import | PASS |
| Manifest schema validation | PASS |
| No arbitrary code execution | PASS |
| No unsafe deserialization | PASS (JSON only) |
| No automatic model execution | PASS |
| Reject unexpected paths | PASS |
| Zip-slip prevention | NOT_APPLICABLE (no archive extraction in ADP-M02) |
| Configurable size limits | NOT_IMPLEMENTED (documented) |

## 7. Defects Found and Fixed

| ID | Severity | Description | Status |
|---|---|---|---|
| ADP02-D01 | MEDIUM | Preprocessing shape-chain test did not exercise the chain (missing `input_schema`) | **FIXED** in test |
| ADP02-D02 | LOW | Migration test hardcoded version 3, broke at version 4 | **FIXED** — uses `LATEST_SCHEMA_VERSION` |

## 8. Limitations

- Only `CUSTOM_MANIFEST` is inspectable.
- ONNX inspection requires the optional `onnx` package and is not implemented.
- No conversion, quantization execution or optimization.
- No numerical validation against test vectors.
- No runtime adapter or compatibility computation.
- No GUI.
