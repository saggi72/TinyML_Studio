"""Integration tests for VS1-B firmware build, static analysis, benchmark repo."""

from __future__ import annotations

from pathlib import Path

import pytest

from tinyml.adapters.firmware.build import (
    BuildError,
    build_firmware,
    check_reproducibility,
)
from tinyml.adapters.firmware.generator import (
    FIRMWARE_GENERATOR_VERSION,
    compute_firmware_hash,
    generate_firmware_package,
)
from tinyml.adapters.firmware.static_analysis import analyse_build, compare_estimate_vs_static
from tinyml.adapters.firmware.toolchain import detect_toolchain
from tinyml.application.pipeline.runner import run_pipeline
from tinyml.domain.pipeline import (
    FeatureSpec,
    ModelKind,
    ModelSpec,
    PipelineSpec,
    WindowSpec,
    group_split,
    make_windows,
)
from tinyml.infrastructure.database.database import Database
from tinyml.infrastructure.datasets.synthetic import generate_synthetic_dataset
from tinyml.infrastructure.repositories.benchmark_repository import (
    BenchmarkError,
    BenchmarkMeasurement,
    BenchmarkRepository,
    EvidenceKind,
)

TOOLCHAIN_AVAILABLE = detect_toolchain()["arm-none-eabi-gcc"].available
requires_toolchain = pytest.mark.skipif(
    not TOOLCHAIN_AVAILABLE, reason="DEPENDENCY_MISSING: arm-none-eabi-gcc"
)


def _spec(kind: ModelKind = ModelKind.DECISION_TREE) -> PipelineSpec:
    return PipelineSpec(
        dataset_version_id="s",
        window=WindowSpec(
            window_length=256,
            hop_length=128,
            sample_rate_hz=1000.0,
            channels=("channel_a", "channel_b"),
        ),
        features=FeatureSpec(),
        model=ModelSpec(kind=kind, hyperparameters={"max_depth": 6}),
        seed=42,
    )


@pytest.fixture(scope="module")
def pipeline_result(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("vs1b")
    dataset = generate_synthetic_dataset(
        tmp / "ds", seed=42, sessions_per_class=2, samples_per_session=512
    )
    spec = _spec()
    result = run_pipeline(spec, list(dataset.files), tmp / "out")
    return {"tmp": tmp, "dataset": dataset, "spec": spec, "result": result}


def _vectors(pipeline_result) -> list[dict]:  # noqa: ANN001
    from tinyml.domain.importing.reader import ReadRequest
    from tinyml.infrastructure.importing.readers.csv_reader import CsvReader

    dataset = pipeline_result["dataset"]
    spec = pipeline_result["spec"]
    result = pipeline_result["result"]
    reader = CsvReader(
        timestamp_column="timestamp",
        label_column="label",
        group_column="session",
        sample_rate_hz=1000.0,
    )
    rows = []
    for path in dataset.files:
        for batch in reader.read(ReadRequest(path=path, chunk_size=4096)):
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
    _train, test = group_split(windows, seed=spec.seed)
    by_class: dict[str, list] = {}
    for window in test:
        by_class.setdefault(window.label, []).append(window)
    class_names = result.model_json["class_names"]
    vectors = []
    for label, group in by_class.items():
        for window in group[:4]:
            vectors.append(
                {
                    "window": [list(row) for row in window.samples],
                    "n_samples": window.n_samples,
                    "n_channels": window.n_channels,
                    "expected_class": class_names.index(label),
                    "expected_scores": [0.0] * len(class_names),
                }
            )
    return vectors


# -- firmware generation ------------------------------------------------------


def test_firmware_generation_deterministic(pipeline_result) -> None:  # noqa: ANN001
    tmp = pipeline_result["tmp"]
    result = pipeline_result["result"]
    spec = pipeline_result["spec"]
    vectors = _vectors(pipeline_result)

    first = generate_firmware_package(
        tmp / "fw_a", vectors, artifact_hash="abc", spec_hash=spec.spec_hash(),
        generated_src=result.generated_dir,
    )
    second = generate_firmware_package(
        tmp / "fw_b", vectors, artifact_hash="abc", spec_hash=spec.spec_hash(),
        generated_src=result.generated_dir,
    )

    assert compute_firmware_hash(first) == compute_firmware_hash(second)


def test_firmware_has_no_date_or_time(pipeline_result) -> None:  # noqa: ANN001
    tmp = pipeline_result["tmp"]
    result = pipeline_result["result"]
    spec = pipeline_result["spec"]
    package = generate_firmware_package(
        tmp / "fw_c", _vectors(pipeline_result), artifact_hash="abc",
        spec_hash=spec.spec_hash(), generated_src=result.generated_dir,
    )

    for source in package.all_sources():
        text = source.read_text(encoding="utf-8")
        assert "__DATE__" not in text
        assert "__TIME__" not in text


def test_firmware_has_no_absolute_paths(pipeline_result) -> None:  # noqa: ANN001
    tmp = pipeline_result["tmp"]
    result = pipeline_result["result"]
    spec = pipeline_result["spec"]
    package = generate_firmware_package(
        tmp / "fw_d", _vectors(pipeline_result), artifact_hash="abc",
        spec_hash=spec.spec_hash(), generated_src=result.generated_dir,
    )

    for source in package.all_sources():
        text = source.read_text(encoding="utf-8")
        assert str(tmp) not in text


def test_firmware_header_has_provenance(pipeline_result) -> None:  # noqa: ANN001
    tmp = pipeline_result["tmp"]
    result = pipeline_result["result"]
    spec = pipeline_result["spec"]
    package = generate_firmware_package(
        tmp / "fw_e", _vectors(pipeline_result), artifact_hash="deadbeef",
        spec_hash=spec.spec_hash(), generated_src=result.generated_dir,
    )

    header = package.main_c.read_text(encoding="utf-8")
    assert FIRMWARE_GENERATOR_VERSION in header
    assert "deadbeef" in header
    assert "DO NOT EDIT" in header


# -- build --------------------------------------------------------------------


@requires_toolchain
def test_build_o2_succeeds(pipeline_result) -> None:  # noqa: ANN001
    tmp = pipeline_result["tmp"]
    result = pipeline_result["result"]
    spec = pipeline_result["spec"]
    package = generate_firmware_package(
        tmp / "fw_build_o2", _vectors(pipeline_result), artifact_hash="abc",
        spec_hash=spec.spec_hash(), generated_src=result.generated_dir,
    )

    build = build_firmware(package, variant="O2")

    assert build.ok, build.log[-2000:]
    assert build.elf is not None and build.elf.is_file()
    assert build.elf_sha256


@requires_toolchain
def test_build_os_succeeds(pipeline_result) -> None:  # noqa: ANN001
    tmp = pipeline_result["tmp"]
    result = pipeline_result["result"]
    spec = pipeline_result["spec"]
    package = generate_firmware_package(
        tmp / "fw_build_os", _vectors(pipeline_result), artifact_hash="abc",
        spec_hash=spec.spec_hash(), generated_src=result.generated_dir,
    )

    build = build_firmware(package, variant="Os")

    assert build.ok, build.log[-2000:]


@requires_toolchain
def test_build_reproducible(pipeline_result) -> None:  # noqa: ANN001
    tmp = pipeline_result["tmp"]
    result = pipeline_result["result"]
    spec = pipeline_result["spec"]
    package = generate_firmware_package(
        tmp / "fw_repro", _vectors(pipeline_result), artifact_hash="abc",
        spec_hash=spec.spec_hash(), generated_src=result.generated_dir,
    )

    reproducibility = check_reproducibility(package, variant="O2")

    assert reproducibility["reproducible"] is True


def test_build_invalid_variant(pipeline_result) -> None:  # noqa: ANN001
    tmp = pipeline_result["tmp"]
    result = pipeline_result["result"]
    spec = pipeline_result["spec"]
    package = generate_firmware_package(
        tmp / "fw_bad", _vectors(pipeline_result), artifact_hash="abc",
        spec_hash=spec.spec_hash(), generated_src=result.generated_dir,
    )

    with pytest.raises(BuildError, match="Unsupported variant"):
        build_firmware(package, variant="O3")


@requires_toolchain
def test_static_analysis_from_build(pipeline_result) -> None:  # noqa: ANN001
    tmp = pipeline_result["tmp"]
    result = pipeline_result["result"]
    spec = pipeline_result["spec"]
    package = generate_firmware_package(
        tmp / "fw_static", _vectors(pipeline_result), artifact_hash="abc",
        spec_hash=spec.spec_hash(), generated_src=result.generated_dir,
    )
    build = build_firmware(package, variant="O2")

    size_text = build.log.split("$ size\n")[-1]
    report = analyse_build(size_text)

    assert report.sections.text > 0
    assert report.sections.bss > 0
    comparison = compare_estimate_vs_static(result.resource_estimate, report)
    assert comparison["ram"]["static"] > 0


# -- benchmark repository -----------------------------------------------------


@pytest.fixture()
def repository(tmp_path: Path):
    database = Database(tmp_path / "bench.db")
    database.initialize()
    yield BenchmarkRepository(database)
    database.dispose()


def test_measured_requires_session(repository: BenchmarkRepository) -> None:
    run_id = repository.create_run("O2", {"clock": "default"})

    with pytest.raises(BenchmarkError, match="requires a device session"):
        repository.add_measurement(
            run_id,
            BenchmarkMeasurement("latency", "total", 100.0, "cycles", EvidenceKind.MEASURED),
        )


def test_measured_requires_verified_session(repository: BenchmarkRepository) -> None:
    session = repository.create_device_session("stm32f407", identity_verified=False)
    run_id = repository.create_run("O2", {"clock": "default"}, session_id=session.session_id)

    with pytest.raises(BenchmarkError, match="identity check passed"):
        repository.add_measurement(
            run_id,
            BenchmarkMeasurement("latency", "total", 100.0, "cycles", EvidenceKind.MEASURED),
        )


def test_measured_with_verified_session(repository: BenchmarkRepository) -> None:
    session = repository.create_device_session(
        "stm32f407-discovery", idcode="0x413", identity_verified=True
    )
    run_id = repository.create_run("O2", {"clock": "default"}, session_id=session.session_id)

    repository.add_measurement(
        run_id,
        BenchmarkMeasurement("latency", "total", 100.0, "cycles", EvidenceKind.MEASURED),
    )

    measurements = repository.list_measurements(run_id)
    assert measurements[0]["evidence_kind"] == "MEASURED"


def test_simulated_always_allowed(repository: BenchmarkRepository) -> None:
    run_id = repository.create_run("O2", {"fake": True})

    repository.add_measurement(
        run_id,
        BenchmarkMeasurement("latency", "total", 50.0, "cycles", EvidenceKind.SIMULATED),
    )

    assert repository.list_measurements(run_id)[0]["evidence_kind"] == "SIMULATED"


def test_estimated_and_static_allowed(repository: BenchmarkRepository) -> None:
    run_id = repository.create_run("O2", {"estimate": True})

    repository.add_measurement(
        run_id,
        BenchmarkMeasurement("ram", "static", 3188.0, "bytes", EvidenceKind.ESTIMATED),
    )
    repository.add_measurement(
        run_id,
        BenchmarkMeasurement("ram", "static", 7496.0, "bytes", EvidenceKind.STATIC_ANALYSIS),
    )

    assert len(repository.list_measurements(run_id)) == 2


def test_build_record_roundtrip(repository: BenchmarkRepository) -> None:
    record = {"variant": "O2", "elf_sha256": "abc123", "flags": ["-O2"]}

    build_id = repository.save_build_record(record)

    assert repository.get_build_record(build_id)["elf_sha256"] == "abc123"


def test_observation_linked_to_session(repository: BenchmarkRepository) -> None:
    session = repository.create_device_session("stm32f407", identity_verified=True)

    repository.save_observation(session.session_id, "IDCODE", "0x413")

    observations = repository.list_observations(session.session_id)
    assert observations[0]["register"] == "IDCODE"
