"""Integration tests for the ADP-M02 workflow (import → inspect → contract)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tinyml.application.model_artifact import (
    ContractValidator,
    DeploymentContractService,
    ModelArtifactManager,
    ModelInspectionService,
    ModelVersionService,
    PreprocessingContractService,
)
from tinyml.core.events.event_bus import EventBus
from tinyml.core.events.event_types import EventType
from tinyml.core.exceptions import ModelArtifactError, ModelContractError
from tinyml.domain.model_artifact import (
    CompatibilityStatus,
    DType,
    ModelInspectorRegistry,
    ModelLifecycle,
    ModelType,
    OperationType,
    PreprocessingContract,
    PreprocessingOperation,
    SupportStatus,
    get_builtin_format,
)
from tinyml.infrastructure.database.database import Database
from tinyml.infrastructure.model_artifact.inspectors.native_manifest import (
    NativeManifestInspector,
)
from tinyml.infrastructure.repositories.model_artifact_repository import (
    SqliteModelArtifactRepository,
)


@pytest.fixture()
def env(tmp_path: Path):
    project = tmp_path / "project"
    project.mkdir()
    database = Database(tmp_path / "models.db")
    database.initialize()
    repository = SqliteModelArtifactRepository(database)
    bus = EventBus()
    registry = ModelInspectorRegistry()
    registry.register(NativeManifestInspector())
    validator = ContractValidator()
    manager = ModelArtifactManager(repository, bus)
    inspection = ModelInspectionService(repository, registry, bus)
    preprocessing = PreprocessingContractService(repository, validator, bus)
    deployment = DeploymentContractService(repository, validator, bus)
    versions = ModelVersionService(repository)
    yield {
        "project": project,
        "repository": repository,
        "bus": bus,
        "manager": manager,
        "inspection": inspection,
        "preprocessing": preprocessing,
        "deployment": deployment,
        "versions": versions,
    }
    database.dispose()


def _manifest(project: Path, name: str = "model.json") -> Path:
    path = project / name
    path.write_text(
        json.dumps(
            {
                "inputs": [
                    {"input_name": "x", "shape": [1, 128], "dtype": "FLOAT32"}
                ],
                "outputs": [
                    {
                        "output_name": "y",
                        "shape": [1, 3],
                        "dtype": "FLOAT32",
                        "semantic_type": "CLASS_PROBABILITIES",
                    }
                ],
                "operators": [{"operator_id": "op1", "operator_name": "MatMul"}],
            }
        ),
        encoding="utf-8",
    )
    return path


# -- import -------------------------------------------------------------------


def test_import_model_creates_artifact_and_version(env) -> None:
    project = env["project"]
    source = _manifest(project)

    model, version = env["manager"].import_model(
        source, "CUSTOM_MANIFEST", project, model_name="Demo"
    )

    assert model.model_id
    assert version.version == 1
    assert version.artifact_checksum
    assert env["manager"].get_model(model.model_id).checksum == version.artifact_checksum


def test_import_stores_file_and_manifest(env) -> None:
    project = env["project"]
    source = _manifest(project)

    model, _ = env["manager"].import_model(source, "CUSTOM_MANIFEST", project)

    version_dir = project / "artifacts" / "models" / model.model_id / "versions" / "v0001"
    assert (version_dir / "model.bin").is_file()
    assert (version_dir / "manifest.json").is_file()


def test_import_missing_source(env) -> None:
    with pytest.raises(ModelArtifactError, match="Source model file not found"):
        env["manager"].import_model(
            env["project"] / "missing.json", "CUSTOM_MANIFEST", env["project"]
        )


def test_import_unknown_format(env) -> None:
    source = _manifest(env["project"])

    with pytest.raises(ModelArtifactError, match="Unknown model format"):
        env["manager"].import_model(source, "BOGUS_FORMAT", env["project"])


def test_import_emits_events(env) -> None:
    project = env["project"]
    source = _manifest(project)
    seen: list[str] = []
    env["bus"].subscribe("*", lambda e: seen.append(e.event_type))

    env["manager"].import_model(source, "CUSTOM_MANIFEST", project)

    assert EventType.MODEL_ARTIFACT_CREATED in seen
    assert EventType.MODEL_ARTIFACT_IMPORTED in seen


# -- inspection ---------------------------------------------------------------


def test_inspect_after_import(env) -> None:
    project = env["project"]
    source = _manifest(project)
    model, version = env["manager"].import_model(source, "CUSTOM_MANIFEST", project)

    result = env["inspection"].inspect_model(model.model_id, version.version, project)

    assert result.input_schema[0].shape == (1, 128)
    assert result.operators.operator_names == ("MatMul",)
    assert env["manager"].get_model(model.model_id).lifecycle == ModelLifecycle.INSPECTED


def test_inspect_emits_event(env) -> None:
    project = env["project"]
    source = _manifest(project)
    model, version = env["manager"].import_model(source, "CUSTOM_MANIFEST", project)
    seen: list[str] = []
    env["bus"].subscribe("*", lambda e: seen.append(e.event_type))

    env["inspection"].inspect_model(model.model_id, version.version, project)

    assert EventType.MODEL_ARTIFACT_INSPECTED in seen


def test_validate_model_structure(env) -> None:
    project = env["project"]
    source = _manifest(project)
    model, version = env["manager"].import_model(source, "CUSTOM_MANIFEST", project)

    assert env["inspection"].validate_model_structure(model.model_id, version.version, project)


def test_inspect_unsupported_format(env) -> None:
    """A format without an inspector must fail cleanly, not crash."""
    project = env["project"]
    source = project / "model.tflite"
    source.write_bytes(b"fake")
    model = env["manager"].create_model("TFLite", ModelType.CUSTOM, "tensorflow", "TFLITE")
    from tinyml.domain.model_artifact import ModelVersion

    env["repository"].save_version(
        ModelVersion(
            version_id="v1",
            model_id=model.model_id,
            version=1,
            artifact_checksum="abc",
            artifact_format="TFLITE",
            artifact_location="model.bin",
            artifact_size_bytes=4,
        )
    )

    from tinyml.core.exceptions import ModelInspectionError

    with pytest.raises(ModelInspectionError, match="No inspector available"):
        env["inspection"].inspect_model(model.model_id, 1, project)


# -- integrity ----------------------------------------------------------------


def test_integrity_check_passes(env) -> None:
    project = env["project"]
    source = _manifest(project)
    model, version = env["manager"].import_model(source, "CUSTOM_MANIFEST", project)

    assert env["manager"].validate_artifact_integrity(model.model_id, 1, project)


def test_integrity_check_detects_tampering(env) -> None:
    project = env["project"]
    source = _manifest(project)
    model, _ = env["manager"].import_model(source, "CUSTOM_MANIFEST", project)
    model_file = (
        project / "artifacts" / "models" / model.model_id / "versions" / "v0001" / "model.bin"
    )
    model_file.write_bytes(b"tampered")

    assert not env["manager"].validate_artifact_integrity(model.model_id, 1, project)


# -- versions -----------------------------------------------------------------


def test_create_second_version(env) -> None:
    project = env["project"]
    source = _manifest(project)
    model, _ = env["manager"].import_model(source, "CUSTOM_MANIFEST", project)
    source2 = _manifest(project, "model_v2.json")

    version2 = env["manager"].create_version(
        model.model_id, source2, project, changelog="retrained"
    )

    assert version2.version == 2
    assert version2.parent_version == 1
    assert len(env["manager"].list_versions(model.model_id)) == 2


def test_duplicate_version_rejected(env) -> None:
    project = env["project"]
    source = _manifest(project)
    model, version = env["manager"].import_model(source, "CUSTOM_MANIFEST", project)

    with pytest.raises(ModelArtifactError, match="already exists"):
        env["repository"].save_version(version)


def test_version_lineage(env) -> None:
    project = env["project"]
    source = _manifest(project)
    model, _ = env["manager"].import_model(source, "CUSTOM_MANIFEST", project)
    env["manager"].create_version(model.model_id, _manifest(project, "v2.json"), project)

    lineage = env["versions"].get_lineage(model.model_id)

    assert [entry["version"] for entry in lineage] == [1, 2]
    assert lineage[1]["parent_version"] == 1


def test_immutability_check(env) -> None:
    project = env["project"]
    source = _manifest(project)
    model, version = env["manager"].import_model(source, "CUSTOM_MANIFEST", project)

    assert env["versions"].validate_immutability(
        model.model_id, 1, version.artifact_checksum
    )

    with pytest.raises(ModelArtifactError, match="checksum changed"):
        env["versions"].validate_immutability(model.model_id, 1, "different")


def test_compare_versions(env) -> None:
    project = env["project"]
    source = _manifest(project)
    model, _ = env["manager"].import_model(source, "CUSTOM_MANIFEST", project)
    env["manager"].create_version(model.model_id, _manifest(project, "v2.json"), project)

    diff = env["versions"].compare_versions(model.model_id, 1, 2)

    assert "same_checksum" in diff


# -- preprocessing contract ---------------------------------------------------


def test_preprocessing_contract_create_and_validate(env) -> None:
    project = env["project"]
    source = _manifest(project)
    model, version = env["manager"].import_model(source, "CUSTOM_MANIFEST", project)
    env["inspection"].inspect_model(model.model_id, version.version, project)
    inspected = env["manager"].get_model(model.model_id)

    contract = PreprocessingContract(
        input_schema=inspected.input_schema[0],
        operations=[
            PreprocessingOperation(
                operation_id="op1",
                operation_type=OperationType.STANDARDIZATION,
                parameters={"mean": [0.0], "std": [1.0]},
                output_shape=(1, 128),
                dtype=DType.FLOAT32,
            )
        ],
        output_schema=inspected.input_schema[0],
    )
    env["preprocessing"].create_contract(contract)

    result = env["preprocessing"].validate_contract(contract, inspected.input_schema)

    assert result.status.value == "PASSED"
    stored = env["preprocessing"].get_contract(contract.contract_id)
    assert stored.contract_id == contract.contract_id


def test_preprocessing_contract_export(env, tmp_path: Path) -> None:
    contract = PreprocessingContract()
    path = tmp_path / "pre.json"

    env["preprocessing"].export_contract(contract, path)

    assert json.loads(path.read_text(encoding="utf-8"))["contract_id"] == contract.contract_id


# -- deployment contract ------------------------------------------------------


def test_deployment_contract_starts_pending(env) -> None:
    project = env["project"]
    source = _manifest(project)
    model, version = env["manager"].import_model(source, "CUSTOM_MANIFEST", project)
    env["inspection"].inspect_model(model.model_id, version.version, project)

    contract = env["deployment"].create_contract(model.model_id, version.version)

    assert contract.compatibility_status == CompatibilityStatus.PENDING
    assert contract.target_id is None


def test_deployment_contract_validate(env) -> None:
    project = env["project"]
    source = _manifest(project)
    model, version = env["manager"].import_model(source, "CUSTOM_MANIFEST", project)
    env["inspection"].inspect_model(model.model_id, version.version, project)
    contract = env["deployment"].create_contract(model.model_id, version.version)

    result = env["deployment"].validate_contract(contract.contract_id)

    assert result.status.value == "PASSED"


def test_deployment_contract_cannot_claim_compatible(env) -> None:
    project = env["project"]
    source = _manifest(project)
    model, version = env["manager"].import_model(source, "CUSTOM_MANIFEST", project)
    contract = env["deployment"].create_contract(model.model_id, version.version)

    with pytest.raises(ModelContractError, match="does not compute compatibility"):
        env["deployment"].set_compatibility_status(
            contract.contract_id, CompatibilityStatus.COMPATIBLE
        )


def test_deployment_contract_update_resets_compatibility(env) -> None:
    project = env["project"]
    source = _manifest(project)
    model, version = env["manager"].import_model(source, "CUSTOM_MANIFEST", project)
    contract = env["deployment"].create_contract(model.model_id, version.version)

    updated = env["deployment"].update_contract(contract.contract_id, target_id="stm32f407")

    assert updated.target_id == "stm32f407"
    assert updated.compatibility_status == CompatibilityStatus.PENDING


def test_deployment_contract_export(env, tmp_path: Path) -> None:
    project = env["project"]
    source = _manifest(project)
    model, version = env["manager"].import_model(source, "CUSTOM_MANIFEST", project)
    contract = env["deployment"].create_contract(model.model_id, version.version)
    path = tmp_path / "contract.json"

    env["deployment"].export_contract(contract, path)

    assert json.loads(path.read_text(encoding="utf-8"))["contract_id"] == contract.contract_id


# -- persistence --------------------------------------------------------------


def test_model_persists_across_repository_instances(env, tmp_path: Path) -> None:
    project = env["project"]
    source = _manifest(project)
    model, version = env["manager"].import_model(source, "CUSTOM_MANIFEST", project)

    database = Database(tmp_path / "models.db")
    database.initialize()
    fresh = SqliteModelArtifactRepository(database)

    assert fresh.get_model(model.model_id).model_name == model.model_name
    assert fresh.get_version(model.model_id, 1).artifact_checksum == version.artifact_checksum
    database.dispose()


def test_missing_model_raises(env) -> None:
    with pytest.raises(ModelArtifactError, match="Model not found"):
        env["manager"].get_model("missing")


def test_archive_model(env) -> None:
    project = env["project"]
    source = _manifest(project)
    model, _ = env["manager"].import_model(source, "CUSTOM_MANIFEST", project)

    archived = env["manager"].archive_model(model.model_id, project)

    assert archived.lifecycle == ModelLifecycle.ARCHIVED


# -- format honesty -----------------------------------------------------------


def test_only_native_manifest_is_supported() -> None:
    supported = [
        f for f in __import__(
            "tinyml.domain.model_artifact.formats", fromlist=["BUILTIN_FORMATS"]
        ).BUILTIN_FORMATS
        if f.support_status == SupportStatus.SUPPORTED
    ]

    assert [f.format_id for f in supported] == ["CUSTOM_MANIFEST"]


def test_onnx_declared_dependency_missing() -> None:
    onnx = get_builtin_format("ONNX")

    assert onnx.support_status == SupportStatus.DEPENDENCY_MISSING
    assert onnx.inspection_capability is False
