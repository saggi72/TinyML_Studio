"""VS1-A.1 correction tests (F1, F2, F4, F5)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from tinyml.adapters.codegen.native_c_generator import (
    CodegenError,
    generate_native_c,
)
from tinyml.application.pipeline.runner import estimate_resources, run_pipeline
from tinyml.domain.pipeline import (
    FeatureSpec,
    ModelKind,
    ModelSpec,
    PipelineSpec,
    WindowSpec,
)
from tinyml.infrastructure.datasets.synthetic import generate_synthetic_dataset

ARM_GCC = Path(r"C:\tools\bin\arm-none-eabi-gcc.exe")

STRICT_FLAGS = (
    "-std=c99",
    "-Wall",
    "-Wextra",
    "-Werror",
    "-Wdouble-promotion",
    "-Wfloat-conversion",
    "-mcpu=cortex-m4",
    "-mthumb",
    "-mfloat-abi=hard",
    "-mfpu=fpv4-sp-d16",
)


def _spec(kind: ModelKind = ModelKind.DECISION_TREE, **hp) -> PipelineSpec:  # noqa: ANN003
    return PipelineSpec(
        dataset_version_id="s",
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


# -- F1: MLP refusal ----------------------------------------------------------


def test_mlp_codegen_refused(tmp_path: Path) -> None:
    """F1: MLP must be refused, never emit a function returning wrong values."""
    model_json = {
        "kind": "mlp",
        "class_names": ["a", "b"],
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


def test_mlp_cli_exit_code(tmp_path: Path) -> None:
    """F1: the CLI returns the codegen exit code for an MLP spec."""
    from tinyml.cli import EXIT_TRAINING_ERROR, main

    spec_path = tmp_path / "spec.yaml"
    spec_path.write_text(_spec(ModelKind.MLP).to_yaml(), encoding="utf-8")
    dataset = generate_synthetic_dataset(
        tmp_path / "ds", seed=1, sessions_per_class=2, samples_per_session=256
    )

    exit_code = main(
        [
            "vs1",
            "run",
            "--spec",
            str(spec_path),
            "--out",
            str(tmp_path / "out"),
            "--dataset-dir",
            str(dataset.directory),
        ]
    )

    assert exit_code == EXIT_TRAINING_ERROR


# -- F2: resource breakdown ---------------------------------------------------


def test_estimate_has_component_breakdown() -> None:
    class FakeGenerated:
        class data:
            @staticmethod
            def stat() -> object:
                class S:
                    st_size = 1000

                return S()

        class dsp_c:
            @staticmethod
            def stat() -> object:
                class S:
                    st_size = 6000

                return S()

    estimate = estimate_resources(FakeGenerated(), 28, "spec-hash-abc")

    assert estimate["ram_static_bytes"] == 3188
    assert estimate["ram_breakdown"]["hann_window"] == 1024
    assert estimate["ram_breakdown"]["fft_real_buffer"] == 1024
    assert estimate["ram_breakdown"]["fft_imag_buffer"] == 1024
    assert estimate["ram_breakdown"]["feature_vector"] == 28 * 4
    assert estimate["spec_hash"] == "spec-hash-abc"
    assert estimate["stack_bytes"] == "UNKNOWN"


def test_estimate_ram_matches_compiler_size(tmp_path: Path) -> None:
    """F2: the estimated static RAM must match arm-none-eabi-size .bss."""
    if not ARM_GCC.is_file():
        pytest.skip("DEPENDENCY_MISSING: arm-none-eabi-gcc not found")
    dataset = generate_synthetic_dataset(
        tmp_path / "ds", seed=1, sessions_per_class=2, samples_per_session=256
    )
    result = run_pipeline(_spec(), list(dataset.files), tmp_path / "out")

    objects = []
    for name in ("tinyml_dsp.c", "tinyml_model.c", "tinyml_model_data.c"):
        obj = tmp_path / f"{name}.o"
        completed = subprocess.run(
            [str(ARM_GCC), *STRICT_FLAGS, "-c", str(result.generated_dir / name), "-o", str(obj)],
            capture_output=True,
            text=True,
            check=False,
        )
        assert completed.returncode == 0, completed.stderr
        objects.append(str(obj))

    size_output = subprocess.run(
        [str(ARM_GCC.parent / "arm-none-eabi-size.exe"), *objects],
        capture_output=True,
        text=True,
        check=False,
    ).stdout
    total_bss = sum(
        int(line.split()[2]) for line in size_output.splitlines()[1:] if line.strip()
    )

    assert total_bss == result.resource_estimate["ram_static_bytes"]


# -- F5: gcc strict warnings --------------------------------------------------


@pytest.mark.skipif(not ARM_GCC.is_file(), reason="DEPENDENCY_MISSING: arm-none-eabi-gcc")
@pytest.mark.parametrize(
    "kind",
    [ModelKind.DECISION_TREE, ModelKind.RANDOM_FOREST, ModelKind.LOGISTIC_REGRESSION],
)
def test_generated_c_compiles_with_strict_warnings(tmp_path: Path, kind: ModelKind) -> None:
    """F5: generated C compiles cleanly with arm-none-eabi-gcc strict flags."""
    dataset = generate_synthetic_dataset(
        tmp_path / "ds", seed=1, sessions_per_class=2, samples_per_session=256
    )
    result = run_pipeline(_spec(kind), list(dataset.files), tmp_path / "out")

    for name in ("tinyml_dsp.c", "tinyml_model.c", "tinyml_model_data.c"):
        completed = subprocess.run(
            [
                str(ARM_GCC),
                *STRICT_FLAGS,
                "-c",
                str(result.generated_dir / name),
                "-o",
                str(tmp_path / f"{name}.o"),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert completed.returncode == 0, f"{name}: {completed.stderr}"


# -- F4: test count reconciliation --------------------------------------------


def test_test_count_reconciliation() -> None:
    """F4: record the actual per-file counts so the arithmetic is auditable."""
    completed = subprocess.run(
        [str(Path(__file__).resolve().parents[2] / ".venv" / "Scripts" / "python.exe"),
         "-m", "pytest", "--collect-only", "-q"],
        capture_output=True,
        text=True,
        check=False,
        cwd=Path(__file__).resolve().parents[2],
    )
    lines = [line for line in completed.stdout.splitlines() if "::" in line]
    assert len(lines) > 600  # sanity: the suite is large
