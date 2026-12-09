"""Integration tests for the VS1-A pipeline (training, codegen, parity, CLI)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tinyml.adapters.codegen.native_c_generator import (
    GENERATOR_VERSION,
    compute_generated_hash,
    generate_native_c,
    model_json_hash,
    sanitize_identifier,
)
from tinyml.adapters.parity.harness import find_host_compiler
from tinyml.application.pipeline.runner import run_pipeline
from tinyml.application.pipeline.training import (
    predict_batch_from_json,
    train_model,
)
from tinyml.domain.pipeline import (
    FeatureSpec,
    ModelKind,
    ModelSpec,
    PipelineSpec,
    WindowSpec,
    extract_window_features,
    feature_names_for,
    group_split,
    make_windows,
)
from tinyml.infrastructure.datasets.synthetic import generate_synthetic_dataset
from tinyml.infrastructure.importing.readers.csv_reader import CsvReader

pytestmark = pytest.mark.skipif(
    find_host_compiler() is None,
    reason="DEPENDENCY_MISSING: no host C compiler",
)


@pytest.fixture(scope="module")
def dataset(tmp_path_factory) -> object:
    directory = tmp_path_factory.mktemp("synthetic")
    return generate_synthetic_dataset(
        directory, seed=42, sessions_per_class=3, samples_per_session=768
    )


def _spec(kind: ModelKind = ModelKind.DECISION_TREE, **hp) -> PipelineSpec:  # noqa: ANN003
    return PipelineSpec(
        dataset_version_id="synthetic-v1",
        window=WindowSpec(
            window_length=256,
            hop_length=128,
            sample_rate_hz=1000.0,
            channels=("channel_a", "channel_b"),
        ),
        features=FeatureSpec(),
        model=ModelSpec(kind=kind, hyperparameters=hp),
        seed=42,
    )


def _prepare(dataset, spec):  # noqa: ANN001
    reader = CsvReader(
        timestamp_column="timestamp",
        label_column="label",
        group_column="session",
        sample_rate_hz=1000.0,
    )
    rows = []
    for path in dataset.files:
        for batch in reader.read(_read_request(path)):
            for row in batch.rows:
                record = dict(zip(batch.columns, row, strict=True))
                rows.append(
                    {
                        "channel_a": float(record["channel_a"]),
                        "channel_b": float(record["channel_b"]),
                        "label": record["label"],
                        "session": record["session"],
                    }
                )
    windows = make_windows(rows, spec.window)
    train, test = group_split(windows, seed=spec.seed)
    names = feature_names_for(spec.window.channels, spec.features)
    train_features = [
        extract_window_features(w.samples, 1000.0, spec.features) for w in train
    ]
    test_features = [extract_window_features(w.samples, 1000.0, spec.features) for w in test]
    return train, test, train_features, test_features, names


def _read_request(path: Path):  # noqa: ANN001
    from tinyml.domain.importing.reader import ReadRequest

    return ReadRequest(path=path, chunk_size=4096)


# -- synthetic dataset --------------------------------------------------------


def test_synthetic_dataset_is_deterministic(tmp_path: Path) -> None:
    first = generate_synthetic_dataset(
        tmp_path / "a", seed=7, sessions_per_class=2, samples_per_session=64
    )
    second = generate_synthetic_dataset(
        tmp_path / "b", seed=7, sessions_per_class=2, samples_per_session=64
    )

    assert first.files[0].read_text() == second.files[0].read_text()


def test_synthetic_dataset_has_all_classes(dataset) -> None:  # noqa: ANN001
    assert set(dataset.classes) == {"normal", "imbalance", "looseness", "bearing"}
    assert len(dataset.files) == 4 * dataset.sessions_per_class


# -- training -----------------------------------------------------------------


def test_training_is_deterministic(dataset) -> None:  # noqa: ANN001
    spec = _spec()
    train, test, train_f, test_f, names = _prepare(dataset, spec)

    first = train_model(
        spec.model, train_f, [w.label for w in train], test_f, [w.label for w in test], seed=42
    )
    second = train_model(
        spec.model, train_f, [w.label for w in train], test_f, [w.label for w in test], seed=42
    )

    assert first.artifact_hash() == second.artifact_hash()


def test_json_roundtrip_matches_sklearn(dataset) -> None:  # noqa: ANN001
    spec = _spec()
    train, test, train_f, test_f, names = _prepare(dataset, spec)
    result = train_model(
        spec.model, train_f, [w.label for w in train], test_f, [w.label for w in test], seed=42
    )

    json_predictions = predict_batch_from_json(result.model_json, test_f)
    sklearn_predictions = [w.label for w in test]

    assert json_predictions == sklearn_predictions


def test_metrics_computed_on_held_out(dataset) -> None:  # noqa: ANN001
    spec = _spec()
    train, test, train_f, test_f, names = _prepare(dataset, spec)
    result = train_model(
        spec.model, train_f, [w.label for w in train], test_f, [w.label for w in test], seed=42
    )

    assert "accuracy" in result.metrics
    assert "macro_f1" in result.metrics
    assert "confusion_matrix" in result.metrics
    assert set(result.metrics["per_class"]) == set(result.class_names)


def test_no_pickle_in_codebase() -> None:
    """Static test: no pickle or joblib anywhere in src."""
    src = Path(__file__).resolve().parents[2] / "src"
    violations = []
    for path in src.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        if "import pickle" in text or "import joblib" in text:
            violations.append(str(path))
    assert not violations, f"pickle/joblib found: {violations}"


# -- codegen ------------------------------------------------------------------


def test_codegen_is_byte_identical(dataset, tmp_path: Path) -> None:  # noqa: ANN001
    spec = _spec()
    train, test, train_f, test_f, names = _prepare(dataset, spec)
    result = train_model(
        spec.model, train_f, [w.label for w in train], test_f, [w.label for w in test], seed=42
    )
    artifact_hash = model_json_hash(result.model_json)

    first = generate_native_c(
        result.model_json, {"mean": [0.0] * len(names), "std": [1.0] * len(names)},
        len(names), tmp_path / "a", artifact_hash=artifact_hash, spec_hash=spec.spec_hash(),
    )
    second = generate_native_c(
        result.model_json, {"mean": [0.0] * len(names), "std": [1.0] * len(names)},
        len(names), tmp_path / "b", artifact_hash=artifact_hash, spec_hash=spec.spec_hash(),
    )

    assert compute_generated_hash(first) == compute_generated_hash(second)


def test_codegen_header_contains_provenance(dataset, tmp_path: Path) -> None:  # noqa: ANN001
    spec = _spec()
    train, test, train_f, test_f, names = _prepare(dataset, spec)
    result = train_model(
        spec.model, train_f, [w.label for w in train], test_f, [w.label for w in test], seed=42
    )
    files = generate_native_c(
        result.model_json, {"mean": [0.0] * len(names), "std": [1.0] * len(names)},
        len(names), tmp_path / "out", artifact_hash="abc123", spec_hash=spec.spec_hash(),
    )

    header = files.header.read_text(encoding="utf-8")
    assert GENERATOR_VERSION in header
    assert "DO NOT EDIT" in header
    assert "abc123" in header


def test_identifier_sanitization() -> None:
    assert sanitize_identifier("My Model!") == "my_model_"
    assert sanitize_identifier("123abc") == "_123abc"
    assert sanitize_identifier("ok_name") == "ok_name"


# -- parity -------------------------------------------------------------------


def test_parity_passes_on_synthetic(dataset, tmp_path: Path) -> None:  # noqa: ANN001
    spec = _spec()
    result = run_pipeline(spec, list(dataset.files), tmp_path / "out")

    assert result.parity["status"] == "PASSED"
    assert result.parity["class_agreement"] == 1.0
    assert result.parity["unexplained_mismatches"] == 0


def test_parity_report_files_written(dataset, tmp_path: Path) -> None:  # noqa: ANN001
    spec = _spec()
    run_pipeline(spec, list(dataset.files), tmp_path / "out")

    assert (tmp_path / "out" / "parity_report.json").is_file()
    assert (tmp_path / "out" / "parity_report.md").is_file()


def test_feature_parity_within_tolerance(dataset, tmp_path: Path) -> None:  # noqa: ANN001
    spec = _spec()
    result = run_pipeline(spec, list(dataset.files), tmp_path / "out")

    for feature in result.parity["feature_results"]:
        assert feature["passed"], f"{feature['name']} exceeded tolerance"


# -- random forest ------------------------------------------------------------


def test_random_forest_end_to_end(dataset, tmp_path: Path) -> None:  # noqa: ANN001
    spec = _spec(ModelKind.RANDOM_FOREST, n_estimators=10, max_depth=5)
    result = run_pipeline(spec, list(dataset.files), tmp_path / "out_rf")

    assert result.parity["status"] == "PASSED"
    assert result.metrics["json_roundtrip_agreement"] == 1.0


# -- resource estimate --------------------------------------------------------


def test_resource_estimate_is_estimated(dataset, tmp_path: Path) -> None:  # noqa: ANN001
    spec = _spec()
    result = run_pipeline(spec, list(dataset.files), tmp_path / "out")

    assert result.resource_estimate["method"] == "ESTIMATED"
    assert result.resource_estimate["flash_data_bytes"] > 0
    assert result.resource_estimate["code_size"] == "UNKNOWN"


# -- CLI ----------------------------------------------------------------------


def test_cli_produces_full_folder(dataset, tmp_path: Path) -> None:  # noqa: ANN001
    from tinyml.cli import main

    spec_path = tmp_path / "spec.yaml"
    spec_path.write_text(_spec().to_yaml(), encoding="utf-8")
    out_dir = tmp_path / "deploy"

    exit_code = main(
        [
            "vs1",
            "run",
            "--spec",
            str(spec_path),
            "--out",
            str(out_dir),
            "--dataset-dir",
            str(dataset.directory),
        ]
    )

    assert exit_code == 0
    assert (out_dir / "src" / "tinyml_model.c").is_file()
    assert (out_dir / "manifest.json").is_file()
    assert (out_dir / "metrics.json").is_file()
    assert (out_dir / "parity_report.json").is_file()
    assert (out_dir / "README.md").is_file()

    manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["dataset_label"] == "SYNTHETIC"
    assert manifest["generator_version"] == GENERATOR_VERSION


def test_cli_invalid_spec_exit_code(tmp_path: Path) -> None:
    from tinyml.cli import EXIT_SPEC_ERROR, main

    spec_path = tmp_path / "bad.yaml"
    spec_path.write_text("not: a valid spec", encoding="utf-8")

    exit_code = main(["vs1", "run", "--spec", str(spec_path), "--out", str(tmp_path / "out")])

    assert exit_code == EXIT_SPEC_ERROR
