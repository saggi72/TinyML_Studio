"""Unit tests for model inspectors (ADP-M02)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tinyml.core.exceptions import ModelInspectionError
from tinyml.domain.model_artifact import (
    ModelInspectorRegistry,
    SemanticType,
)
from tinyml.infrastructure.model_artifact.inspectors.native_manifest import (
    NATIVE_FORMAT_ID,
    NativeManifestInspector,
)
from tinyml.infrastructure.model_artifact.inspectors.onnx import OnnxInspector


@pytest.fixture()
def manifest_file(tmp_path: Path) -> Path:
    path = tmp_path / "model.json"
    path.write_text(
        json.dumps(
            {
                "inputs": [
                    {
                        "input_name": "x",
                        "shape": [1, 128],
                        "dtype": "FLOAT32",
                        "semantic_type": "FEATURE_VECTOR",
                    }
                ],
                "outputs": [
                    {
                        "output_name": "y",
                        "shape": [1, 3],
                        "dtype": "FLOAT32",
                        "semantic_type": "CLASS_PROBABILITIES",
                    }
                ],
                "operators": [
                    {"operator_id": "op1", "operator_name": "MatMul"},
                    {"operator_id": "op2", "operator_name": "Relu"},
                ],
                "quantization": {"quantization_type": "NONE"},
            }
        ),
        encoding="utf-8",
    )
    return path


def test_native_inspector_metadata() -> None:
    meta = NativeManifestInspector().metadata()

    assert meta.inspector_id == "native_manifest"
    assert NATIVE_FORMAT_ID in meta.supported_formats


def test_native_inspect(manifest_file: Path) -> None:
    result = NativeManifestInspector().inspect("m1", manifest_file)

    assert result.model_id == "m1"
    assert result.input_schema[0].shape == (1, 128)
    assert result.output_schema[0].semantic_type == SemanticType.CLASS_PROBABILITIES
    assert result.operators.operator_names == ("MatMul", "Relu")
    assert "FLOAT32" in result.dtypes


def test_native_extract_shapes(manifest_file: Path) -> None:
    shapes = NativeManifestInspector().extract_shapes(manifest_file)

    assert (1, 128) in shapes
    assert (1, 3) in shapes


def test_native_validate_artifact(manifest_file: Path) -> None:
    assert NativeManifestInspector().validate_artifact(manifest_file) is True


def test_native_validate_invalid(tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_text("{not json", encoding="utf-8")

    assert NativeManifestInspector().validate_artifact(path) is False


def test_native_inspect_invalid_raises(tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_text("{not json", encoding="utf-8")

    with pytest.raises(ModelInspectionError, match="Cannot read native manifest"):
        NativeManifestInspector().inspect("m1", path)


def test_native_inspect_non_mapping(tmp_path: Path) -> None:
    path = tmp_path / "list.json"
    path.write_text("[]", encoding="utf-8")

    with pytest.raises(ModelInspectionError, match="must be a mapping"):
        NativeManifestInspector().inspect("m1", path)


def test_native_dynamic_dimensions(tmp_path: Path) -> None:
    path = tmp_path / "dyn.json"
    path.write_text(
        json.dumps(
            {
                "inputs": [{"input_name": "x", "shape": [-1, 10], "dtype": "FLOAT32"}],
                "outputs": [],
            }
        ),
        encoding="utf-8",
    )

    result = NativeManifestInspector().inspect("m1", path)

    assert result.input_schema[0].has_dynamic_dimensions


def test_native_multiple_inputs_outputs(tmp_path: Path) -> None:
    path = tmp_path / "multi.json"
    path.write_text(
        json.dumps(
            {
                "inputs": [
                    {"input_name": "a", "shape": [1, 4], "dtype": "FLOAT32"},
                    {"input_name": "b", "shape": [1, 4], "dtype": "FLOAT32"},
                ],
                "outputs": [
                    {"output_name": "c", "shape": [1, 2], "dtype": "FLOAT32"},
                    {"output_name": "d", "shape": [1, 2], "dtype": "FLOAT32"},
                ],
            }
        ),
        encoding="utf-8",
    )

    result = NativeManifestInspector().inspect("m1", path)

    assert len(result.input_schema) == 2
    assert len(result.output_schema) == 2


def test_native_unknown_operator_preserved(tmp_path: Path) -> None:
    path = tmp_path / "op.json"
    path.write_text(
        json.dumps(
            {
                "inputs": [],
                "outputs": [],
                "operators": [{"operator_id": "op1", "operator_name": "VendorCustomOp"}],
            }
        ),
        encoding="utf-8",
    )

    result = NativeManifestInspector().inspect("m1", path)

    assert result.operators.operator_names == ("VendorCustomOp",)


# -- ONNX ---------------------------------------------------------------------


def test_onnx_reports_dependency_status() -> None:
    meta = OnnxInspector().metadata()

    assert meta.inspector_id == "onnx"
    # Either available or missing — never silently "supported".
    assert meta.dependency_status.value in ("AVAILABLE", "DEPENDENCY_MISSING")


def test_onnx_inspect_without_dependency_raises(tmp_path: Path) -> None:
    path = tmp_path / "model.onnx"
    path.write_bytes(b"fake")
    inspector = OnnxInspector()

    if inspector.metadata().dependency_status.value == "DEPENDENCY_MISSING":
        with pytest.raises(ModelInspectionError, match="requires the optional 'onnx'"):
            inspector.inspect("m1", path)
    else:
        with pytest.raises(ModelInspectionError, match="not implemented"):
            inspector.inspect("m1", path)


# -- registry -----------------------------------------------------------------


def test_registry_register_and_resolve() -> None:
    registry = ModelInspectorRegistry()
    registry.register(NativeManifestInspector())

    inspector = registry.resolve(NATIVE_FORMAT_ID)

    assert isinstance(inspector, NativeManifestInspector)


def test_registry_duplicate_rejected() -> None:
    registry = ModelInspectorRegistry()
    registry.register(NativeManifestInspector())

    with pytest.raises(ModelInspectionError, match="Duplicate inspector"):
        registry.register(NativeManifestInspector())


def test_registry_unknown_format() -> None:
    registry = ModelInspectorRegistry()

    with pytest.raises(ModelInspectionError, match="No inspector available"):
        registry.resolve("TFLITE")


def test_registry_dependency_missing() -> None:
    registry = ModelInspectorRegistry()
    registry.register(OnnxInspector())

    if OnnxInspector().metadata().dependency_status.value == "DEPENDENCY_MISSING":
        with pytest.raises(ModelInspectionError, match="missing dependencies"):
            registry.resolve("ONNX")


def test_registry_list_inspectors() -> None:
    registry = ModelInspectorRegistry()
    registry.register(NativeManifestInspector())
    registry.register(OnnxInspector())

    assert len(registry.list_inspectors()) == 2
