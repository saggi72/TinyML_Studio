# ADP-M02 — Model Artifact & Deployment Contract

Tài liệu của ADP-M02: quản lý model artifact, versioning, inspection và deployment contract.

## Cấu trúc

| File | Nội dung |
|---|---|
| `architecture/adp_m02_repository_audit.md` | Audit repository + quyết định reuse/extend |
| `architecture/adp_m02_model_artifact_architecture.md` | Domain model, lifecycle, storage, inspector |
| `architecture/adp_m02_deployment_contract.md` | Deployment contract + compatibility rules |
| `guides/model_artifact_schema.md` | Schema artifact, input/output, operator, quantization |
| `guides/preprocessing_contract.md` | Preprocessing operations + required parameters |
| `guides/model_import_export.md` | Import/inspect/version/export workflow |
| `validation/adp_m02_validation_report.md` | Kết quả kiểm định + defect |

## Nội dung chính

- `ModelArtifact` + `ModelVersion` (immutable, SHA-256, lineage)
- Lifecycle 11 trạng thái với allowed transitions
- `ModelInspector` port + registry; NativeManifest (working), ONNX (DEPENDENCY_MISSING)
- Preprocessing/Postprocessing contracts với `REQUIRED_PARAMETERS`
- `DeploymentContract` — compatibility luôn PENDING, không thể claim COMPATIBLE
- Migration 4: 6 bảng model

## Kết quả

- 111 tests mới, full suite 479 pass, coverage 88%, ruff sạch.
- Trạng thái: **READY WITH CONDITIONS** (chỉ CUSTOM_MANIFEST inspect được).
