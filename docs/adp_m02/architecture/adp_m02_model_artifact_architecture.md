# ADP-M02 — MODEL ARTIFACT ARCHITECTURE

**Date:** 2026-12-09
**Scope:** Model Artifact & Deployment Contract
**Status:** Implemented and tested

---

## 1. Overview

ADP-M02 manages the model lifecycle from training output to deployment-ready artifact:

```
Training Output → Model Artifact → Inspection → Validation → Deployment Contract
```

It does **not** train, convert, quantize or deploy models. It records what a model is,
what it needs, and what contract it must satisfy.

## 2. Layers

| Layer | Files | Responsibility |
|---|---|---|
| Domain | `domain/model_artifact/{formats,schemas,operators,contracts,quantization,lifecycle,artifact,deployment_contract,inspector,validation,repository}.py` | Models, lifecycle, ports |
| Application | `application/model_artifact/{model_artifact_manager,model_inspection_service,preprocessing_contract_service,deployment_contract_service,model_version_service,contract_validator}.py` | Use cases |
| Infrastructure | `infrastructure/model_artifact/{storage,inspectors/*}.py`, `infrastructure/repositories/model_artifact_repository.py` | Storage, inspectors, SQLite |

Domain has no PyQt6, SQLAlchemy or GUI dependency.

## 3. Domain Model

| Entity | Purpose |
|---|---|
| `ModelArtifact` | Central model identity + metadata + lifecycle |
| `ModelVersion` | Immutable version snapshot with checksum and lineage |
| `ModelFormat` | Declared format with independent support flags |
| `ModelInputSchema` / `ModelOutputSchema` | Tensor contracts (shape, dtype, semantics) |
| `ModelOperator` / `OperatorManifest` | Computational graph operators |
| `PreprocessingContract` / `PostprocessingContract` | Data contracts with explicit parameters |
| `QuantizationMetadata` | Quantization parameters (never invented) |
| `DeploymentContract` | Model ↔ target/runtime agreement |
| `ModelValidationResult` | Structured validation outcome |

## 4. Lifecycle

```
CREATED → INSPECTED → VALIDATED → EVALUATED → DEPLOYMENT_READY
   ↓          ↓           ↓           ↓
INVALID  INSPECTION_  VALIDATION_  EVALUATION_
          FAILED       FAILED       FAILED
                              ↓
                        DEPRECATED → ARCHIVED
```

Re-validation is allowed from failed states. Terminal states (`DEPRECATED`, `ARCHIVED`)
cannot transition. Artifact bytes of a released version never change.

## 5. Storage

```
<project>/artifacts/models/<model_id>/versions/v0001/
    manifest.json
    model.bin
    preprocessing.json
    postprocessing.json
    operators.json
    quantization.json
    validation/validation_report.json
```

Reuses `compute_checksum` and `atomic_write_json` from the existing storage layer.
Path traversal is rejected; overwrites require explicit `overwrite=True`.

## 6. Inspector Framework

`ModelInspector` port with `inspect()`, `extract_input_schema()`, `extract_output_schema()`,
`extract_operators()`, `extract_dtypes()`, `extract_shapes()`, `extract_quantization()`,
`validate_artifact()`.

| Inspector | Format | Status |
|---|---|---|
| `NativeManifestInspector` | CUSTOM_MANIFEST | AVAILABLE — full inspection |
| `OnnxInspector` | ONNX | DEPENDENCY_MISSING when `onnx` absent; extraction NOT_IMPLEMENTED |

## 7. Format Support (honest)

| Format | Support status | Inspection |
|---|---|---|
| CUSTOM_MANIFEST | SUPPORTED | Yes |
| ONNX | DEPENDENCY_MISSING | No |
| TFLITE / TFLITE_MICRO / TF_SAVEDMODEL / PYTORCH_EXPORT / NATIVE_C / NATIVE_CPP / CLASSICAL_NATIVE | NOT_IMPLEMENTED | No |

Declaring a format does not mean it can be read, inspected or converted.

## 8. Persistence

Migration 4 adds `model_artifacts`, `model_versions`, `preprocessing_contracts`,
`postprocessing_contracts`, `deployment_contracts`, `model_validation_results`.
Identity columns + JSON payload; no model bytes in SQLite.

## 9. Public API

| Service | Methods |
|---|---|
| `ModelArtifactManager` | create_model, import_model, get_model, list_models, create_version, get_version, list_versions, archive_model, validate_artifact_integrity, get_lineage, export_manifest |
| `ModelInspectionService` | inspect_model, get_inspection_result, validate_model_structure |
| `PreprocessingContractService` | create_contract, get_contract, validate_contract, compare_contracts, export_contract |
| `PostprocessingContractService` | create_contract, get_contract, validate_contract, export_contract |
| `DeploymentContractService` | create_contract, get_contract, list_contracts, validate_contract, update_contract, set_compatibility_status, export_contract |
| `ModelVersionService` | create_version, compare_versions, get_lineage, validate_immutability |

## 10. Events

`model.artifact.created`, `model.artifact.imported`, `model.artifact.inspected`,
`model.artifact.validated`, `model.version.created`, `model.contract.created`,
`model.contract.validated`.

## 11. Known Limitations

- No model conversion, quantization execution or optimization.
- No runtime adapter or automatic runtime selection.
- ONNX inspection not implemented (dependency optional).
- No numerical validation against test vectors (contract only).
- No GUI.
