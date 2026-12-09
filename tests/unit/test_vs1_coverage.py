"""Coverage tests for VS1-A modules below the 85% gate (VS1-A C2)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tinyml.adapters.codegen.native_c_generator import (
    CodegenError,
    _format_float,
    generate_native_c,
    model_json_hash,
)
from tinyml.application.pipeline.training import (
    DependencyMissingError,
    TrainingError,
    _build_estimator,
    _export_linear,
    _export_mlp,
    _tree_predict,
    predict_from_json,
)
from tinyml.domain.pipeline import ModelKind, ModelSpec

# -- training coverage --------------------------------------------------------


def test_build_estimator_unknown_kind() -> None:
    class FakeKind:
        value = "bogus"

    spec = ModelSpec(kind=ModelKind.DECISION_TREE)
    spec = ModelSpec.__new__(ModelSpec)
    object.__setattr__(spec, "kind", FakeKind())
    object.__setattr__(spec, "hyperparameters", {})

    with pytest.raises(TrainingError, match="Unsupported model kind"):
        _build_estimator(spec, 42)


def test_export_unknown_kind() -> None:
    from tinyml.application.pipeline.training import export_model_json

    class FakeKind:
        value = "bogus"

    spec = ModelSpec.__new__(ModelSpec)
    object.__setattr__(spec, "kind", FakeKind())
    object.__setattr__(spec, "hyperparameters", {})

    with pytest.raises(TrainingError, match="Unsupported model kind"):
        export_model_json(None, spec, ["a"])


def test_predict_unknown_json_kind() -> None:
    with pytest.raises(TrainingError, match="Unsupported model JSON kind"):
        predict_from_json({"kind": "bogus", "class_names": ["a"]}, [1.0])


def test_linear_export_and_predict() -> None:
    import numpy as np

    class FakeLinear:
        coef_ = np.array([[1.0, 2.0], [3.0, 4.0]])
        intercept_ = np.array([0.5, -0.5])

    model_json = _export_linear(FakeLinear(), ["a", "b"])

    assert model_json["kind"] == "logistic_regression"
    assert predict_from_json(model_json, [1.0, 1.0]) in ("a", "b")


def test_mlp_export_and_predict() -> None:
    import numpy as np

    class FakeMlp:
        # Layer 0: 2 inputs -> 2 hidden; layer 1: 2 hidden -> 2 outputs.
        coefs_ = [np.array([[1.0, 0.0], [0.0, 1.0]]), np.array([[1.0, 0.0], [0.0, 1.0]])]
        intercepts_ = [np.array([0.0, 0.0]), np.array([0.0, 0.0])]

    model_json = _export_mlp(FakeMlp(), ["a", "b"])

    assert model_json["kind"] == "mlp"
    assert model_json["activation"] == "relu"
    assert predict_from_json(model_json, [1.0, 1.0]) in ("a", "b")


def test_tree_predict_leaf() -> None:
    tree = {
        "feature": [-2],
        "threshold": [0.0],
        "left": [-1],
        "right": [-1],
        "value": [[0.1, 0.9]],
    }

    assert _tree_predict(tree, [1.0]) == 1


def test_dependency_missing_error_type() -> None:
    assert issubclass(DependencyMissingError, TrainingError)


# -- codegen coverage ---------------------------------------------------------


def test_format_float_integer_looking() -> None:
    assert _format_float(0.0) == "0.0f"
    assert _format_float(1.0) == "1.0f"
    assert _format_float(0.5) == "0.5f"


def test_format_float_nan_and_inf() -> None:
    assert _format_float(float("nan")) == "0.0f"
    assert _format_float(float("inf")) == "0.0f"
    assert _format_float(1e40) == "0.0f"


def test_codegen_unsupported_kind(tmp_path: Path) -> None:
    with pytest.raises(CodegenError, match="Unsupported model kind"):
        generate_native_c(
            {"kind": "bogus", "class_names": ["a"]},
            {"mean": [0.0], "std": [1.0]},
            1,
            tmp_path / "out",
            artifact_hash="abc",
            spec_hash="def",
        )


def test_codegen_mlp_refused(tmp_path: Path) -> None:
    """VS1-A.1 F1: MLP codegen must refuse, never emit a function returning wrong values."""
    model_json = {
        "kind": "mlp",
        "class_names": ["a", "b"],
        "activation": "relu",
        "coefs": [[[1.0, 0.0], [0.0, 1.0]], [[1.0], [1.0]]],
        "intercepts": [[0.0, 0.0], [0.0]],
    }

    with pytest.raises(CodegenError, match="NOT_IMPLEMENTED"):
        generate_native_c(
            model_json,
            {"mean": [0.0, 0.0], "std": [1.0, 1.0]},
            2,
            tmp_path / "out",
            artifact_hash="abc",
            spec_hash="def",
        )


def test_model_json_hash_deterministic() -> None:
    model_json = {"kind": "decision_tree", "class_names": ["a"]}

    assert model_json_hash(model_json) == model_json_hash(model_json)


# -- runner coverage ----------------------------------------------------------


def test_runner_dependency_missing_path(tmp_path: Path, monkeypatch) -> None:  # noqa: ANN001
    """When sklearn is missing the runner surfaces DEPENDENCY_MISSING."""
    from tinyml.application.pipeline import runner

    def boom(*args, **kwargs):  # noqa: ANN002, ANN003
        raise DependencyMissingError("scikit-learn missing", code="DEPENDENCY_MISSING")

    monkeypatch.setattr(runner, "train_model", boom)

    from tinyml.domain.pipeline import FeatureSpec, PipelineSpec, WindowSpec
    from tinyml.infrastructure.datasets.synthetic import generate_synthetic_dataset

    dataset = generate_synthetic_dataset(
        tmp_path / "ds", seed=1, sessions_per_class=2, samples_per_session=256
    )
    spec = PipelineSpec(
        dataset_version_id="d",
        window=WindowSpec(
            window_length=128,
            hop_length=64,
            sample_rate_hz=1000.0,
            channels=("channel_a", "channel_b"),
        ),
        features=FeatureSpec(),
        model=ModelSpec(kind=ModelKind.DECISION_TREE),
        seed=1,
    )

    with pytest.raises(DependencyMissingError):
        runner.run_pipeline(spec, list(dataset.files), tmp_path / "out")


def test_runner_progress_callback(tmp_path: Path) -> None:  # noqa: ANN001
    from tinyml.application.pipeline.runner import run_pipeline
    from tinyml.domain.pipeline import FeatureSpec, PipelineSpec, WindowSpec
    from tinyml.infrastructure.datasets.synthetic import generate_synthetic_dataset

    dataset = generate_synthetic_dataset(
        tmp_path / "ds", seed=1, sessions_per_class=2, samples_per_session=256
    )
    spec = PipelineSpec(
        dataset_version_id="d",
        window=WindowSpec(
            window_length=128,
            hop_length=64,
            sample_rate_hz=1000.0,
            channels=("channel_a", "channel_b"),
        ),
        features=FeatureSpec(),
        model=ModelSpec(kind=ModelKind.DECISION_TREE),
        seed=1,
    )
    stages: list[str] = []

    run_pipeline(
        spec, list(dataset.files), tmp_path / "out",
        progress_callback=lambda stage, fraction: stages.append(stage),
    )

    assert "csv_read" in stages
    assert "training" in stages
    assert "done" in stages


def test_runner_worker_main(tmp_path: Path) -> None:  # noqa: ANN001
    """The worker entry point streams JSON-lines and returns 0."""
    from tinyml.application.pipeline.runner import main
    from tinyml.domain.pipeline import FeatureSpec, PipelineSpec, WindowSpec
    from tinyml.infrastructure.datasets.synthetic import generate_synthetic_dataset

    dataset = generate_synthetic_dataset(
        tmp_path / "ds", seed=1, sessions_per_class=2, samples_per_session=256
    )
    spec = PipelineSpec(
        dataset_version_id="d",
        window=WindowSpec(
            window_length=128,
            hop_length=64,
            sample_rate_hz=1000.0,
            channels=("channel_a", "channel_b"),
        ),
        features=FeatureSpec(),
        model=ModelSpec(kind=ModelKind.DECISION_TREE),
        seed=1,
    )
    request_path = tmp_path / "request.json"
    request_path.write_text(
        json.dumps(
            {
                "spec": spec.to_dict(),
                "csv_paths": [str(p) for p in dataset.files],
                "output_dir": str(tmp_path / "out"),
            }
        ),
        encoding="utf-8",
    )

    exit_code = main([str(request_path)])

    assert exit_code == 0


def test_runner_worker_no_args() -> None:
    from tinyml.application.pipeline.runner import main

    assert main([]) == 2
