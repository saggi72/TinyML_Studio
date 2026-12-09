# ADP-M02 — REPOSITORY AUDIT (Model Artifact & Deployment Contract)

**Date:** 2026-12-09
**Scope:** ADP-M02 Model Artifact & Deployment Contract
**Status:** Audit complete — implementation proceeds per the decisions below

---

## 1. Existing Model Infrastructure

| Component | Location | State |
|---|---|---|
| `ModelReference` | `domain/model/model_reference.py` | Frozen pointer: model_id, name, relative_path, framework, version, metadata. No serialization, no lifecycle. |
| Model Registry | — | **Does not exist** |
| Training Run / Experiment | — | **Does not exist** |
| Evaluation Result | — | **Does not exist** |
| Checkpoint / Model Export | — | **Does not exist** |
| Model Metadata / Artifact / Version | — | **Does not exist** |

Conclusion: ADP-M02 creates the model artifact system from scratch. `ModelReference`
remains a lightweight pointer and is **not** replaced.

## 2. Existing Artifact Infrastructure

| Component | Location | Reusable |
|---|---|---|
| `DatasetStorage` | `infrastructure/storage/dataset_storage.py` | Pattern to follow: `_safe_path` traversal guard, atomic writes, checksums, archive/delete |
| `compute_checksum` / `compute_checksum_bytes` | same | **Reuse directly** (SHA-256 streaming) |
| `atomic_write_json` / `atomic_write_text` | `infrastructure/storage/atomic_file.py` | **Reuse directly** |
| `StagingManager` | `infrastructure/importing/staging.py` | Pattern to follow for staging + recovery |
| Project `artifacts/` directory | `PROJECT_SUBDIRECTORIES` | **Reuse** as the model artifact root |
| Path traversal protection | `DatasetStorage._safe_path`, `StagingManager._safe` | Pattern to follow |

No second artifact storage manager will be created: `ModelArtifactStorage` is a
model-specific storage class that reuses the same utilities and conventions.

## 3. Existing Database Infrastructure

| Item | State |
|---|---|
| Migration runner | Versions 1 (Phase 01), 2 (datasets), 3 (hardware hierarchy) |
| SQLAlchemy models | `AppMetadataRecord`, `TaskRecord`, `DatasetRecord`, `DatasetVersionRecord`, `hw_*` (5) |
| Conventions | Identity columns + JSON payload column; `Database.session()` transactions; FK pragma ON |
| Repository pattern | ABC in domain, SQLite implementation in infrastructure |

ADP-M02 adds migration 4 with model tables. No existing table is modified.

## 4. Existing Training/Evaluation Modules

**None exist.** No classical ML, deep learning, training pipeline, evaluation engine,
preprocessing pipeline or feature engineering modules are present. ADP-M02 therefore
defines the contracts (preprocessing/postprocessing) without implementing training.

## 5. Existing Public APIs

- `HardwareService`, `TargetProfileManager`, `CapabilityService` (ADP-M01)
- `ImportService`, `DatasetRepository`, `DatasetStorage` (Phase 02)
- `ProjectManager`, `ConfigManager`, `TaskManager`, `EventBus`, `ServiceRegistry`

## 6. Artifact Ownership

| Artifact kind | Owner | Location |
|---|---|---|
| Datasets | `DatasetStorage` | `<project>/datasets/` |
| Models (new) | `ModelArtifactStorage` | `<project>/artifacts/models/` |
| Import staging | `StagingManager` | `<project>/datasets/.staging/` |
| Model staging (new) | `ModelArtifactStorage` | `<project>/artifacts/models/.staging/` |

## 7. Proposed Extension Architecture

```
domain/model_artifact/
    formats.py          ModelFormat, SupportStatus
    schemas.py          ModelInputSchema, ModelOutputSchema, DType, SemanticType
    operators.py        ModelOperator, OperatorManifest
    contracts.py        PreprocessingContract, PostprocessingContract, Operation
    quantization.py     QuantizationMetadata
    validation.py       ModelValidationResult, ValidationType
    lifecycle.py        ModelLifecycle, allowed transitions
    artifact.py         ModelArtifact, ModelVersion
    deployment_contract.py  DeploymentContract, CompatibilityStatus
    inspector.py        ModelInspector port, InspectionResult
    registry.py         ModelInspectorRegistry
    repository.py       ModelArtifactRepository ABC

application/model_artifact/
    model_artifact_manager.py
    model_inspection_service.py
    preprocessing_contract_service.py
    deployment_contract_service.py
    model_version_service.py
    contract_validator.py

infrastructure/model_artifact/
    storage.py          ModelArtifactStorage
    inspectors/native_manifest.py   NativeManifestInspector
    inspectors/onnx.py              OnnxInspector (DEPENDENCY_MISSING when onnx absent)
    repository.py       SqliteModelArtifactRepository
```

## 8. Migration Impact

| Item | Impact |
|---|---|
| Migration 4 | New tables: `model_artifacts`, `model_versions`, `model_formats`, `preprocessing_contracts`, `postprocessing_contracts`, `deployment_contracts`, `model_validation_results` |
| Existing tables | Untouched |
| Backup | Automatic before upgrade (existing runner behavior) |
| Rollback | Table drops are not automated; backup file is the recovery path |

## 9. Backward Compatibility Risks

| Risk | Mitigation |
|---|---|
| New event types | Additive only |
| New exceptions | Additive only |
| New services in bootstrap | Additive registration |
| `ModelReference` untouched | Legacy pointer keeps working |
| `profiles/` untouched | ADP-M01 profiles unaffected |

## 10. Files to Create

Domain (11), application (6), infrastructure (5), tests (6+), docs (7).

## 11. Files That Must Remain Untouched

`domain/model/model_reference.py`, `domain/dataset/*`, `domain/hardware/*`,
`infrastructure/storage/dataset_storage.py`, `infrastructure/importing/*`,
all Phase 01 / Phase 02 / ADP-M01 tests.

## 12. Decision Table

| Thành phần | Quyết định |
|---|---|
| Existing Model infrastructure | **Create new** (none exists); keep `ModelReference` |
| Existing Artifact Storage | **Reuse utilities** (`compute_checksum`, `atomic_write_*`), follow `DatasetStorage` pattern |
| Existing Database | **Reuse** + migration 4 |
| Existing Event Bus | **Reuse** + `model.*` events |
| Existing Task Manager | **Reuse** if needed (inspection is synchronous in ADP-M02) |
| Existing Validation | **Reuse conventions** (structured issues with severity) |
| New components | Only those listed in §7 |

No second Model Registry, Artifact Storage, Database Manager or Event Bus is created.
