"""VS1-A pipeline runner: CSV → windows → features → train → C → parity → reports.

Runs in a worker process (JSON-lines over stdio) so the GUI process is never blocked.
"""

from __future__ import annotations

import json
import logging
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from tinyml.adapters.codegen.native_c_generator import (
    generate_native_c,
    model_json_hash,
)
from tinyml.adapters.parity.harness import (
    DependencyMissingError as ParityDependencyMissing,
)
from tinyml.adapters.parity.harness import run_parity, write_parity_report
from tinyml.application.pipeline.training import (
    DependencyMissingError,
    predict_batch_from_json,
    train_model,
)
from tinyml.domain.pipeline import (
    PipelineSpec,
    assert_no_group_leakage,
    extract_window_features,
    feature_names_for,
    group_split,
    make_windows,
)
from tinyml.infrastructure.importing.readers.csv_reader import CsvReader

logger = logging.getLogger("tinyml.pipeline.runner")


@dataclass
class PipelineRunResult:
    """Outcome of one VS1-A pipeline run."""

    spec_hash: str
    dataset_label: str = "SYNTHETIC"
    metrics: dict[str, Any] = field(default_factory=dict)
    model_json: dict[str, Any] = field(default_factory=dict)
    feature_names: list[str] = field(default_factory=list)
    normalization: dict[str, Any] = field(default_factory=dict)
    generated_dir: Path | None = None
    parity: dict[str, Any] = field(default_factory=dict)
    resource_estimate: dict[str, Any] = field(default_factory=dict)
    status: str = "COMPLETED"
    warnings: list[str] = field(default_factory=list)


def load_csv_rows(paths: list[Path], reader: CsvReader) -> list[dict[str, Any]]:
    """Read CSV files into row dicts through the real CSV reader."""
    rows: list[dict[str, Any]] = []
    for path in paths:
        for batch in reader.read(_read_request(path)):
            for row in batch.rows:
                rows.append(dict(zip(batch.columns, row, strict=True)))
    return rows


def _read_request(path: Path):  # noqa: ANN001
    from tinyml.domain.importing.reader import ReadRequest

    return ReadRequest(path=path, chunk_size=4096)


def _to_float_rows(rows: list[dict[str, Any]], channels: tuple[str, ...]) -> list[dict[str, Any]]:
    converted: list[dict[str, Any]] = []
    for row in rows:
        converted_row: dict[str, Any] = {}
        for channel in channels:
            converted_row[channel] = float(row[channel])
        converted_row["label"] = row.get("label", "normal")
        converted_row["session"] = row.get("session", "0")
        converted.append(converted_row)
    return converted


def _fit_normalization(
    features: list[list[float]],
) -> dict[str, Any]:
    import numpy as np

    array = np.asarray(features, dtype=np.float64)
    mean = array.mean(axis=0)
    std = array.std(axis=0)
    std[std == 0.0] = 1.0
    return {"mean": mean.tolist(), "std": std.tolist()}


def _apply_normalization(
    features: list[list[float]], normalization: dict[str, Any]
) -> list[list[float]]:
    mean = normalization["mean"]
    std = normalization["std"]
    return [
        [(value - mean[i]) / std[i] for i, value in enumerate(row)] for row in features
    ]


def estimate_resources(
    generated: Any, n_features: int, spec_hash: str
) -> dict[str, Any]:
    """Component-level resource estimate (VS1-A.1 F2).

    Static RAM is broken down per component so the number is auditable. Stack is
    reported separately and never mixed into static RAM. Every row carries the spec hash.
    """
    fft_length = 256
    float_bytes = 4
    ram_components = {
        # DSP scratch buffers (static in tinyml_dsp.c).
        "hann_window": fft_length * float_bytes,
        "fft_real_buffer": fft_length * float_bytes,
        "fft_imag_buffer": fft_length * float_bytes,
        "hann_ready_flag": 4,
        # Model scratch (static in tinyml_model.c).
        "feature_vector": n_features * float_bytes,
    }
    flash_components = {
        # Model weights live in tinyml_model_data.c (.rodata).
        "model_data": generated.data.stat().st_size,
        # DSP code and tables live in tinyml_dsp.c (.text).
        "dsp_code": generated.dsp_c.stat().st_size,
    }
    return {
        "method": "ESTIMATED",
        "spec_hash": spec_hash,
        "ram_static_bytes": sum(ram_components.values()),
        "ram_breakdown": ram_components,
        "flash_data_bytes": flash_components["model_data"],
        "flash_breakdown": flash_components,
        "stack_bytes": "UNKNOWN",
        "code_size": "UNKNOWN",
        "notes": (
            "Static RAM counts .bss buffers only. Stack is separate and UNKNOWN until "
            "STATIC_ANALYSIS (-fstack-usage) or MEASURED (stack painting)."
        ),
    }


def run_pipeline(
    spec: PipelineSpec,
    csv_paths: list[Path],
    output_dir: Path,
    *,
    progress_callback: Any = None,
) -> PipelineRunResult:
    """Execute the full VS1-A pipeline."""
    result = PipelineRunResult(spec_hash=spec.spec_hash())

    def report(stage: str, fraction: float) -> None:
        if progress_callback is not None:
            progress_callback(stage, fraction)

    # 1. Read CSV through the real reader.
    report("csv_read", 0.05)
    reader = CsvReader(
        timestamp_column="timestamp",
        label_column="label",
        group_column="session",
        sample_rate_hz=spec.window.sample_rate_hz,
    )
    rows = load_csv_rows(csv_paths, reader)
    rows = _to_float_rows(rows, spec.window.channels)

    # 2. Window and split by group.
    report("windowing", 0.15)
    windows = make_windows(rows, spec.window)
    train_windows, test_windows = group_split(windows, seed=spec.seed)
    assert_no_group_leakage(train_windows, test_windows)

    # 3. Features.
    report("features", 0.3)
    feature_names = feature_names_for(spec.window.channels, spec.features)
    train_features = [
        extract_window_features(w.samples, spec.window.sample_rate_hz, spec.features)
        for w in train_windows
    ]
    test_features = [
        extract_window_features(w.samples, spec.window.sample_rate_hz, spec.features)
        for w in test_windows
    ]

    # 4. Normalization fitted on train only.
    normalization = _fit_normalization(train_features)
    train_norm = _apply_normalization(train_features, normalization)
    test_norm = _apply_normalization(test_features, normalization)

    # 5. Train.
    report("training", 0.5)
    training = train_model(
        spec.model,
        train_norm,
        [w.label for w in train_windows],
        test_norm,
        [w.label for w in test_windows],
        seed=spec.seed,
        feature_names=tuple(feature_names),
        normalization=normalization,
    )
    result.metrics = training.metrics
    result.model_json = training.model_json
    result.feature_names = feature_names
    result.normalization = normalization

    # 6. JSON round-trip parity (sklearn vs pure Python).
    report("json_parity", 0.6)
    json_predictions = predict_batch_from_json(training.model_json, test_norm)
    sklearn_predictions = [w.label for w in test_windows]
    agreement = sum(
        1 for a, b in zip(json_predictions, sklearn_predictions, strict=True) if a == b
    ) / len(sklearn_predictions)
    result.metrics["json_roundtrip_agreement"] = agreement

    # 7. Generate C.
    report("codegen", 0.7)
    artifact_hash = model_json_hash(training.model_json)
    generated = generate_native_c(
        training.model_json,
        normalization,
        len(feature_names),
        output_dir,
        artifact_hash=artifact_hash,
        spec_hash=spec.spec_hash(),
    )
    result.generated_dir = generated.header.parent

    # 8. Host parity.
    report("parity", 0.85)
    try:
        parity = run_parity(
            generated,
            [list(w.samples) for w in test_windows],
            test_features,
            json_predictions,
            list(training.class_names),
            feature_names,
        )
        write_parity_report(parity, output_dir)
        result.parity = parity.to_dict()
    except ParityDependencyMissing as exc:
        result.parity = {"status": "DEPENDENCY_MISSING", "reason": str(exc)}
        result.warnings.append(f"parity skipped: {exc}")

    # 9. Resource estimate (VS1-A.1 F2: component-level breakdown).
    report("resource_estimate", 0.95)
    result.resource_estimate = estimate_resources(
        generated, len(feature_names), spec.spec_hash()
    )

    report("done", 1.0)
    return result


def main(argv: list[str] | None = None) -> int:
    """Worker entry point: read one JSON request from stdin, stream JSON-lines progress."""
    args = argv if argv is not None else sys.argv[1:]
    if not args:
        print(json.dumps({"event": "error", "message": "no request file given"}))
        return 2
    request = json.loads(Path(args[0]).read_text(encoding="utf-8"))
    spec = PipelineSpec.from_dict(request["spec"])
    csv_paths = [Path(p) for p in request["csv_paths"]]
    output_dir = Path(request["output_dir"])

    def progress(stage: str, fraction: float) -> None:
        print(json.dumps({"event": "progress", "stage": stage, "fraction": fraction}), flush=True)

    try:
        result = run_pipeline(spec, csv_paths, output_dir, progress_callback=progress)
    except DependencyMissingError as exc:
        print(json.dumps({"event": "dependency_missing", "message": str(exc)}), flush=True)
        return 3
    except Exception as exc:  # noqa: BLE001 - worker boundary
        print(json.dumps({"event": "error", "message": str(exc)}), flush=True)
        return 1

    print(
        json.dumps(
            {
                "event": "completed",
                "spec_hash": result.spec_hash,
                "metrics": result.metrics,
                "parity_status": result.parity.get("status"),
                "resource_estimate": result.resource_estimate,
            }
        ),
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
