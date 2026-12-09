"""Integration tests for the ADP-M03 runtime framework.

Uses real SQLite, real ADP-M01 reference profiles and real ADP-M02 artifacts.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tinyml.adapters.runtime.native_c import NativeCAdapter
from tinyml.adapters.runtime.tflite_micro import TfliteMicroAdapter
from tinyml.application.hardware.target_profile_manager import TargetProfileManager
from tinyml.application.model_artifact import (
    ModelArtifactManager,
    ModelInspectionService,
)
from tinyml.application.runtime import CompatibilityEvaluator, RuntimeService
from tinyml.core.events.event_bus import EventBus
from tinyml.core.events.event_types import EventType
from tinyml.core.exceptions import RuntimeErrorBase
from tinyml.domain.hardware import (
    TargetProfileValidator,
    build_target_from_hierarchy,
)
from tinyml.domain.hardware.profile import VerificationStatus
from tinyml.domain.model_artifact import (
    ModelInspectorRegistry,
)
from tinyml.domain.runtime import (
    CheckId,
    CompatibilityStatus,
    ExecutionModel,
    ModelStorageMode,
    OperatorSupport,
    RuntimeAdapterRegistry,
    RuntimeDescriptor,
    SourceRef,
)
from tinyml.infrastructure.database.database import Database
from tinyml.infrastructure.model_artifact.inspectors.native_manifest import (
    NativeManifestInspector,
)
from tinyml.infrastructure.repositories.hardware_repository import SqliteHardwareRepository
from tinyml.infrastructure.repositories.model_artifact_repository import (
    SqliteModelArtifactRepository,
)
from tinyml.infrastructure.repositories.runtime_repository import SqliteRuntimeRepository

PROFILES_DIR = Path(__file__).resolve().parents[2] / "profiles" / "mcu" / "hierarchy"


@pytest.fixture()
def env(tmp_path: Path):
    project = tmp_path / "project"
    project.mkdir()
    database = Database(tmp_path / "runtime.db")
    database.initialize()
    bus = EventBus()

    model_repository = SqliteModelArtifactRepository(database)
    hardware_repository = SqliteHardwareRepository(database)
    runtime_repository = SqliteRuntimeRepository(database)

    inspector_registry = ModelInspectorRegistry()
    inspector_registry.register(NativeManifestInspector())

    model_manager = ModelArtifactManager(model_repository, bus)
    inspection = ModelInspectionService(model_repository, inspector_registry, bus)
    target_manager = TargetProfileManager(
        hardware_repository, TargetProfileValidator(), bus
    )

    registry = RuntimeAdapterRegistry()
    evaluator = CompatibilityEvaluator()
    service = RuntimeService(
        registry,
        evaluator,
        model_repository,
        hardware_repository,
        runtime_repository,
        bus,
    )

    yield {
        "project": project,
        "bus": bus,
        "model_repository": model_repository,
        "hardware_repository": hardware_repository,
        "runtime_repository": runtime_repository,
        "model_manager": model_manager,
        "inspection": inspection,
        "target_manager": target_manager,
        "registry": registry,
        "service": service,
        "inspector_registry": inspector_registry,
    }
    database.dispose()


def _manifest(project: Path, name: str = "model.json") -> Path:
    path = project / name
    path.write_text(
        json.dumps(
            {
                "inputs": [{"input_name": "x", "shape": [1, 128], "dtype": "FLOAT32"}],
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


def _load_stm32_target(env) -> str:  # noqa: ANN001
    manager = env["target_manager"]
    architecture = manager.import_profile(
        "architecture", PROFILES_DIR / "stm32f407_architecture.yaml"
    )
    family = manager.import_profile("family", PROFILES_DIR / "stm32f4_family.yaml")
    chip = manager.import_profile("chip", PROFILES_DIR / "stm32f407vg_chip.yaml")
    board = manager.import_profile("board", PROFILES_DIR / "stm32f407_discovery_board.yaml")
    target = build_target_from_hierarchy(
        "stm32f407-discovery-target", "STM32F407 Discovery", architecture, family, chip, board
    )
    manager.create_profile(target)
    return target.target_id


def _load_esp32_target(env) -> str:  # noqa: ANN001
    manager = env["target_manager"]
    architecture = manager.import_profile(
        "architecture", PROFILES_DIR / "esp32s3_architecture.yaml"
    )
    family = manager.import_profile("family", PROFILES_DIR / "esp32s3_family.yaml")
    chip = manager.import_profile("chip", PROFILES_DIR / "esp32s3_chip.yaml")
    board = manager.import_profile("board", PROFILES_DIR / "esp32s3_devkitc1_board.yaml")
    target = build_target_from_hierarchy(
        "esp32s3-devkitc1-target", "ESP32-S3 DevKitC-1", architecture, family, chip, board
    )
    manager.create_profile(target)
    return target.target_id


def _import_model(env) -> tuple[str, str]:  # noqa: ANN001
    project = env["project"]
    source = _manifest(project)
    model, version = env["model_manager"].import_model(
        source, "CUSTOM_MANIFEST", project, model_name="Demo"
    )
    env["inspection"].inspect_model(model.model_id, version.version, project)
    return model.model_id, version.version_id


# -- service basics -----------------------------------------------------------


def test_list_runtimes_empty(env) -> None:
    assert env["service"].list_runtimes() == []


def test_register_runtime_emits_event(env) -> None:
    seen: list[str] = []
    env["bus"].subscribe("*", lambda e: seen.append(e.event_type))

    env["service"].register_runtime(TfliteMicroAdapter())

    assert EventType.RUNTIME_REGISTERED in seen
    assert len(env["service"].list_runtimes()) == 1


def test_get_descriptor(env) -> None:
    env["service"].register_runtime(NativeCAdapter())

    descriptor = env["service"].get_descriptor("native-c")

    assert descriptor.runtime_id == "native-c"


def test_detect_all(env) -> None:
    env["service"].register_runtime(TfliteMicroAdapter())
    env["service"].register_runtime(NativeCAdapter())

    records = env["service"].detect()

    assert len(records) == 2
    assert all(r.runtime_id for r in records)


def test_detect_emits_event(env) -> None:
    env["service"].register_runtime(NativeCAdapter())
    seen: list[str] = []
    env["bus"].subscribe("*", lambda e: seen.append(e.event_type))

    env["service"].detect("native-c")

    assert EventType.RUNTIME_DETECTION_COMPLETED in seen


# -- compatibility evaluation -------------------------------------------------


def test_evaluate_with_reference_profiles(env) -> None:
    """ADP-M02 artifact + ADP-M01 STM32 target + fake adapter → stored report."""
    from tinyml.domain.hardware.capabilities import ExecutionMode, StorageMode
    from tinyml.domain.model_artifact.deployment_contract import DeploymentContract

    env["service"].register_runtime(_fake_adapter())
    target_id = _load_stm32_target(env)
    model_id, version_id = _import_model(env)
    contract = DeploymentContract(
        model_id=model_id,
        model_version=1,
        target_id=target_id,
        execution_mode=ExecutionMode.BARE_METAL,
        model_storage_mode=StorageMode.EMBEDDED_MODEL,
    )
    env["model_repository"].save_deployment_contract(contract)

    report = env["service"].evaluate_compatibility(
        version_id,
        target_id,
        "fake-runtime",
        model_id=model_id,
        model_version=1,
        deployment_contract_id=contract.contract_id,
    )

    assert report.overall_status == CompatibilityStatus.SUPPORTED
    stored = env["service"].get_report(report.report_id)
    assert stored.content_hash() == report.content_hash()


def test_evaluate_emits_event(env) -> None:
    env["service"].register_runtime(_fake_adapter())
    target_id = _load_stm32_target(env)
    model_id, version_id = _import_model(env)
    seen: list[str] = []
    env["bus"].subscribe("*", lambda e: seen.append(e.event_type))

    env["service"].evaluate_compatibility(
        version_id, target_id, "fake-runtime", model_id=model_id, model_version=1
    )

    assert EventType.COMPATIBILITY_EVALUATED in seen


def test_evaluate_unknown_runtime_emits_failure(env) -> None:
    target_id = _load_stm32_target(env)
    model_id, version_id = _import_model(env)
    seen: list[str] = []
    env["bus"].subscribe("*", lambda e: seen.append(e.event_type))

    with pytest.raises(RuntimeErrorBase, match="Unknown runtime adapter"):
        env["service"].evaluate_compatibility(
            version_id, target_id, "missing", model_id=model_id, model_version=1
        )

    assert EventType.COMPATIBILITY_EVALUATION_FAILED in seen


def test_evaluate_missing_artifact(env) -> None:
    env["service"].register_runtime(_fake_adapter())
    target_id = _load_stm32_target(env)

    with pytest.raises(RuntimeErrorBase, match="Artifact version not found"):
        env["service"].evaluate_compatibility("missing-version", target_id, "fake-runtime")


def test_report_is_immutable(env) -> None:
    env["service"].register_runtime(_fake_adapter())
    target_id = _load_stm32_target(env)
    model_id, version_id = _import_model(env)
    report = env["service"].evaluate_compatibility(
        version_id, target_id, "fake-runtime", model_id=model_id, model_version=1
    )

    with pytest.raises(RuntimeErrorBase, match="already stored"):
        env["runtime_repository"].save_report(report)


def test_list_reports_by_artifact(env) -> None:
    env["service"].register_runtime(_fake_adapter())
    target_id = _load_stm32_target(env)
    model_id, version_id = _import_model(env)
    env["service"].evaluate_compatibility(
        version_id, target_id, "fake-runtime", model_id=model_id, model_version=1
    )

    reports = env["service"].list_reports(artifact_version_id=version_id)

    assert len(reports) == 1


# -- determinism --------------------------------------------------------------


def test_same_inputs_same_content_hash(env) -> None:
    env["service"].register_runtime(_fake_adapter())
    target_id = _load_stm32_target(env)
    model_id, version_id = _import_model(env)

    first = env["service"].evaluate_compatibility(
        version_id, target_id, "fake-runtime", model_id=model_id, model_version=1
    )
    second = env["service"].evaluate_compatibility(
        version_id, target_id, "fake-runtime", model_id=model_id, model_version=1
    )

    assert first.content_hash() == second.content_hash()
    assert first.report_id != second.report_id  # re-evaluation creates a new report


# -- unknown propagation ------------------------------------------------------


def test_unknown_target_fields_produce_unknown_not_supported(env) -> None:
    """ESP32-S3 has FPU=null; a runtime requiring FPU must yield UNKNOWN."""
    env["service"].register_runtime(_fpu_requiring_adapter())
    target_id = _load_esp32_target(env)
    model_id, version_id = _import_model(env)

    report = env["service"].evaluate_compatibility(
        version_id, target_id, "fpu-runtime", model_id=model_id, model_version=1
    )

    arch_check = next(c for c in report.checks if c.check_id == CheckId.ARCHITECTURE_FEATURES)
    assert arch_check.status == CompatibilityStatus.UNKNOWN
    assert report.overall_status != CompatibilityStatus.SUPPORTED


def test_tflite_adapter_gives_unknown_operator_coverage(env) -> None:
    """TFLite Micro has no operator table → operator check UNKNOWN, never SUPPORTED."""
    env["service"].register_runtime(TfliteMicroAdapter())
    target_id = _load_stm32_target(env)
    model_id, version_id = _import_model(env)

    report = env["service"].evaluate_compatibility(
        version_id, target_id, "tflite-micro", model_id=model_id, model_version=1
    )

    operator_check = next(
        c for c in report.checks if c.check_id == CheckId.OPERATOR_COVERAGE
    )
    assert operator_check.status == CompatibilityStatus.UNKNOWN
    assert report.overall_status != CompatibilityStatus.SUPPORTED


# -- persistence --------------------------------------------------------------


def test_report_persists_across_instances(env, tmp_path: Path) -> None:
    env["service"].register_runtime(_fake_adapter())
    target_id = _load_stm32_target(env)
    model_id, version_id = _import_model(env)
    report = env["service"].evaluate_compatibility(
        version_id, target_id, "fake-runtime", model_id=model_id, model_version=1
    )

    database = Database(tmp_path / "runtime.db")
    database.initialize()
    fresh = SqliteRuntimeRepository(database)

    assert fresh.get_report(report.report_id).content_hash() == report.content_hash()
    database.dispose()


def test_descriptor_persisted(env) -> None:
    env["service"].register_runtime(NativeCAdapter())

    assert env["runtime_repository"].get_descriptor("native-c").runtime_id == "native-c"


def test_installation_persisted(env) -> None:
    env["service"].register_runtime(NativeCAdapter())

    env["service"].detect("native-c")

    records = env["service"].list_installations("native-c")
    assert len(records) == 1


# -- security -----------------------------------------------------------------


def test_suspicious_artifact_not_executed(env) -> None:
    """A manifest containing executable-looking content is parsed as data only."""
    project = env["project"]
    path = project / "suspicious.json"
    path.write_text(
        json.dumps(
            {
                "inputs": [{"input_name": "x", "shape": [1, 4], "dtype": "FLOAT32"}],
                "outputs": [],
                "operators": [],
                "__reduce__": "os.system('echo pwned')",
            }
        ),
        encoding="utf-8",
    )
    model, version = env["model_manager"].import_model(
        path, "CUSTOM_MANIFEST", project, model_name="Suspicious"
    )
    env["inspection"].inspect_model(model.model_id, version.version, project)

    # Inspection succeeded as pure data parsing; nothing was executed.
    assert env["model_manager"].get_model(model.model_id).input_schema[0].shape == (1, 4)


# -- helpers ------------------------------------------------------------------


def _fake_adapter() -> object:
    """Deterministic test-only adapter with a verified operator table."""

    class FakeAdapter(NativeCAdapter):
        def descriptor(self) -> RuntimeDescriptor:
            return RuntimeDescriptor(
                runtime_id="fake-runtime",
                display_name="Fake Runtime",
                supported_model_formats=("CUSTOM_MANIFEST",),
                supported_dtypes=("FLOAT32",),
                supported_quantization=("NONE",),
                operators=(
                    OperatorSupport(
                        operator_name="MatMul",
                        supported=True,
                        source=SourceRef(source_type="test", source_name="fake"),
                        verification_state=VerificationStatus.VERIFIED,
                    ),
                ),
                operator_coverage=VerificationStatus.VERIFIED,
                supported_architectures=("ARM Cortex-M4",),
                execution_models=(ExecutionModel.BARE_METAL,),
                model_storage_modes=(ModelStorageMode.EMBEDDED_MODEL,),
                source=SourceRef(source_type="test", source_name="fake"),
                verification_state=VerificationStatus.VERIFIED,
            )

    return FakeAdapter()


def _fpu_requiring_adapter() -> object:
    from tinyml.domain.runtime import CpuFeature

    class FpuAdapter(NativeCAdapter):
        def descriptor(self) -> RuntimeDescriptor:
            return RuntimeDescriptor(
                runtime_id="fpu-runtime",
                display_name="FPU Runtime",
                supported_model_formats=("CUSTOM_MANIFEST",),
                supported_dtypes=("FLOAT32",),
                operators=(
                    OperatorSupport(
                        operator_name="MatMul",
                        supported=True,
                        source=SourceRef(source_type="test", source_name="fake"),
                        verification_state=VerificationStatus.VERIFIED,
                    ),
                ),
                supported_architectures=("Xtensa LX7",),
                required_cpu_features=(CpuFeature.FPU,),
                execution_models=(ExecutionModel.BARE_METAL,),
                model_storage_modes=(ModelStorageMode.EMBEDDED_MODEL,),
                source=SourceRef(source_type="test", source_name="fake"),
                verification_state=VerificationStatus.VERIFIED,
            )

    return FpuAdapter()
