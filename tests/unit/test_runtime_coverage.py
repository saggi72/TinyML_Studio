"""Coverage tests for runtime adapters and repository (ADP-M03.1 C2).

These tests exercise the paths that were below the 85% gate: adapter inspection
delegation, resource estimation, config schema, and repository error paths.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tinyml.adapters.runtime.native_c import NativeCAdapter
from tinyml.adapters.runtime.tflite_micro import TfliteMicroAdapter
from tinyml.core.exceptions import RuntimeErrorBase
from tinyml.domain.model_artifact.inspector import ModelInspectorRegistry
from tinyml.domain.runtime import (
    ConversionRequest,
    DetectionContext,
    IntegrationRequest,
    ModelArtifactVersionRef,
    RuntimeInstallationStatus,
)
from tinyml.domain.runtime.status import CompatibilityStatus
from tinyml.infrastructure.database.database import Database
from tinyml.infrastructure.model_artifact.inspectors.native_manifest import (
    NativeManifestInspector,
)
from tinyml.infrastructure.repositories.runtime_repository import SqliteRuntimeRepository


@pytest.fixture()
def artifact(tmp_path: Path) -> ModelArtifactVersionRef:
    path = tmp_path / "model.json"
    path.write_text(
        json.dumps(
            {
                "inputs": [{"input_name": "x", "shape": [1, 4], "dtype": "FLOAT32"}],
                "outputs": [],
                "operators": [],
            }
        ),
        encoding="utf-8",
    )
    return ModelArtifactVersionRef(
        model_id="m1",
        version=1,
        version_id="v1",
        artifact_format="CUSTOM_MANIFEST",
        artifact_checksum="abc",
        artifact_path=path,
    )


@pytest.fixture()
def registry() -> ModelInspectorRegistry:
    registry = ModelInspectorRegistry()
    registry.register(NativeManifestInspector())
    return registry


# -- adapter inspection delegation --------------------------------------------


def test_tflite_inspect_delegates_to_inspector(
    registry: ModelInspectorRegistry, artifact: ModelArtifactVersionRef
) -> None:
    result = TfliteMicroAdapter(registry).inspect_model(artifact)

    assert result.model_id == "m1"
    assert result.input_schema[0].shape == (1, 4)


def test_native_c_inspect_delegates_to_inspector(
    registry: ModelInspectorRegistry, artifact: ModelArtifactVersionRef
) -> None:
    result = NativeCAdapter(registry).inspect_model(artifact)

    assert result.inspector_id == "native_manifest"


def test_tflite_inspect_without_registry_raises(artifact: ModelArtifactVersionRef) -> None:
    with pytest.raises(RuntimeError, match="requires an inspector registry"):
        TfliteMicroAdapter().inspect_model(artifact)


def test_native_c_inspect_without_registry_raises(artifact: ModelArtifactVersionRef) -> None:
    with pytest.raises(RuntimeError, match="requires an inspector registry"):
        NativeCAdapter().inspect_model(artifact)


def test_tflite_inspect_without_path_raises(registry: ModelInspectorRegistry) -> None:
    artifact = ModelArtifactVersionRef(
        model_id="m1",
        version=1,
        version_id="v1",
        artifact_format="CUSTOM_MANIFEST",
        artifact_checksum="abc",
        artifact_path=None,
    )

    with pytest.raises(RuntimeError, match="Artifact path is required"):
        TfliteMicroAdapter(registry).inspect_model(artifact)


def test_native_c_inspect_without_path_raises(registry: ModelInspectorRegistry) -> None:
    artifact = ModelArtifactVersionRef(
        model_id="m1",
        version=1,
        version_id="v1",
        artifact_format="CUSTOM_MANIFEST",
        artifact_checksum="abc",
        artifact_path=None,
    )

    with pytest.raises(RuntimeError, match="Artifact path is required"):
        NativeCAdapter(registry).inspect_model(artifact)


# -- adapter misc paths -------------------------------------------------------


def test_tflite_evaluate_compatibility_raises(artifact: ModelArtifactVersionRef) -> None:
    with pytest.raises(RuntimeError, match="Use CompatibilityEvaluator"):
        TfliteMicroAdapter().evaluate_compatibility(artifact)


def test_native_c_evaluate_compatibility_raises(artifact: ModelArtifactVersionRef) -> None:
    with pytest.raises(RuntimeError, match="Use CompatibilityEvaluator"):
        NativeCAdapter().evaluate_compatibility(artifact)


def test_tflite_runtime_config_schema() -> None:
    schema = TfliteMicroAdapter().runtime_config_schema()

    assert "arena_size_bytes" in schema.keys


def test_native_c_runtime_config_schema() -> None:
    schema = NativeCAdapter().runtime_config_schema()

    assert "static_allocation" in schema.keys


def test_native_c_convert_not_implemented(artifact: ModelArtifactVersionRef) -> None:
    result = NativeCAdapter().convert(ConversionRequest(artifact=artifact))

    assert result.status == CompatibilityStatus.NOT_IMPLEMENTED
    assert "not implemented" in result.message.lower()


def test_native_c_integration_not_implemented(artifact: ModelArtifactVersionRef) -> None:
    spec = NativeCAdapter().integration_code_spec(IntegrationRequest(artifact=artifact))

    assert spec.status == CompatibilityStatus.NOT_IMPLEMENTED


def test_native_c_estimate_resources_not_implemented(artifact: ModelArtifactVersionRef) -> None:
    estimate = NativeCAdapter().estimate_resources(artifact)

    assert estimate.status == CompatibilityStatus.NOT_IMPLEMENTED
    assert estimate.method == "NOT_IMPLEMENTED"


def test_tflite_estimate_resources_not_implemented(artifact: ModelArtifactVersionRef) -> None:
    estimate = TfliteMicroAdapter().estimate_resources(artifact)

    assert estimate.status == CompatibilityStatus.NOT_IMPLEMENTED


def test_native_c_detection_is_builtin() -> None:
    record = NativeCAdapter().detect_installation(DetectionContext())

    assert record.method == "builtin"
    assert record.status == RuntimeInstallationStatus.AVAILABLE


# -- repository error paths ---------------------------------------------------


@pytest.fixture()
def repository(tmp_path: Path):
    database = Database(tmp_path / "cov.db")
    database.initialize()
    yield SqliteRuntimeRepository(database)
    database.dispose()


def test_get_missing_descriptor(repository: SqliteRuntimeRepository) -> None:
    with pytest.raises(RuntimeErrorBase, match="descriptor not found"):
        repository.get_descriptor("missing")


def test_get_missing_report(repository: SqliteRuntimeRepository) -> None:
    with pytest.raises(RuntimeErrorBase, match="report not found"):
        repository.get_report("missing")


def test_list_descriptors_empty(repository: SqliteRuntimeRepository) -> None:
    assert repository.list_descriptors() == []


def test_list_installations_empty(repository: SqliteRuntimeRepository) -> None:
    assert repository.list_installations() == []


def test_list_reports_empty(repository: SqliteRuntimeRepository) -> None:
    assert repository.list_reports() == []


def test_descriptor_upsert(repository: SqliteRuntimeRepository) -> None:
    descriptor = TfliteMicroAdapter().descriptor()
    repository.save_descriptor(descriptor)

    updated = NativeCAdapter().descriptor()
    repository.save_descriptor(updated)

    assert repository.get_descriptor("native-c").runtime_id == "native-c"


def test_installation_persisted_and_listed(repository: SqliteRuntimeRepository) -> None:
    record = NativeCAdapter().detect_installation(DetectionContext())
    repository.save_installation(record)

    listed = repository.list_installations("native-c")

    assert len(listed) == 1
    assert listed[0].status == RuntimeInstallationStatus.AVAILABLE


def test_check_results_listed(repository: SqliteRuntimeRepository) -> None:
    from tinyml.domain.runtime import (
        CheckId,
        CompatibilityCheckResult,
        CompatibilityReport,
        CompatibilityRequest,
    )

    artifact = ModelArtifactVersionRef(
        model_id="m1",
        version=1,
        version_id="v1",
        artifact_format="CUSTOM_MANIFEST",
        artifact_checksum="abc",
    )
    request = CompatibilityRequest(
        artifact=artifact, target_profile_id="t1", runtime_id="native-c"
    )
    report = CompatibilityReport(
        request=request,
        runtime_descriptor_version=1,
        checks=(
            CompatibilityCheckResult(
                check_id=CheckId.MODEL_FORMAT, status=CompatibilityStatus.SUPPORTED
            ),
        ),
        overall_status=CompatibilityStatus.SUPPORTED,
    )
    repository.save_report(report)

    results = repository.list_check_results(report.report_id)

    assert len(results) == 1
    assert results[0]["check_id"] == "MODEL_FORMAT"
