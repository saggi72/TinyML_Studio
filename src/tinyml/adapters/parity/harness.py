"""Host parity harness: compile generated C and compare against Python.

Detects a host C compiler through the existing detection helpers. No compiler found →
``DEPENDENCY_MISSING``; never PASS.
"""

from __future__ import annotations

import ctypes
import json
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from tinyml.adapters.codegen.native_c_generator import GeneratedFiles
from tinyml.core.exceptions import TinyMLException

#: Documented per-feature tolerances (absolute, relative).
FEATURE_TOLERANCES: dict[str, tuple[float, float]] = {
    "mean": (1e-4, 1e-4),
    "std": (1e-4, 1e-4),
    "rms": (1e-4, 1e-4),
    "min": (1e-4, 1e-4),
    "max": (1e-4, 1e-4),
    "peak_to_peak": (1e-4, 1e-4),
    "skewness": (1e-3, 1e-3),
    "kurtosis": (1e-2, 1e-2),
    "crest_factor": (1e-3, 1e-3),
    "zero_crossing_rate": (0.0, 0.0),
    "fft_band": (1e-2, 1e-2),
}

#: Margin epsilon below which a class mismatch is explained as a float32 boundary case.
MISMATCH_MARGIN_EPSILON = 1e-3


class ParityError(TinyMLException):
    """Parity harness failure."""

    default_code = "PARITY_ERROR"


class DependencyMissingError(ParityError):
    """A required tool (compiler) is not available."""

    default_code = "DEPENDENCY_MISSING"


@dataclass
class FeatureParity:
    """Per-feature parity result."""

    name: str
    max_abs_error: float
    max_rel_error: float
    tolerance_abs: float
    tolerance_rel: float
    passed: bool


@dataclass
class ParityReport:
    """Full parity report."""

    compiler: str
    feature_results: list[FeatureParity] = field(default_factory=list)
    class_agreement: float = 0.0
    mismatches: list[dict[str, Any]] = field(default_factory=list)
    explained_mismatches: int = 0
    unexplained_mismatches: int = 0
    max_score_difference: float = 0.0
    passed: bool = False
    status: str = "FAILED"

    def to_dict(self) -> dict[str, Any]:
        return {
            "compiler": self.compiler,
            "feature_results": [
                {
                    "name": r.name,
                    "max_abs_error": r.max_abs_error,
                    "max_rel_error": r.max_rel_error,
                    "tolerance_abs": r.tolerance_abs,
                    "tolerance_rel": r.tolerance_rel,
                    "passed": r.passed,
                }
                for r in self.feature_results
            ],
            "class_agreement": self.class_agreement,
            "mismatches": self.mismatches,
            "explained_mismatches": self.explained_mismatches,
            "unexplained_mismatches": self.unexplained_mismatches,
            "max_score_difference": self.max_score_difference,
            "passed": self.passed,
            "status": self.status,
        }

    def to_markdown(self) -> str:
        lines = [
            "# Host Parity Report",
            "",
            f"- Compiler: `{self.compiler}`",
            f"- Status: **{self.status}**",
            f"- Class agreement: {self.class_agreement:.4%}",
            f"- Explained mismatches: {self.explained_mismatches}",
            f"- Unexplained mismatches: {self.unexplained_mismatches}",
            f"- Max score difference: {self.max_score_difference:.6g}",
            "",
            "## Feature parity",
            "",
            "| Feature | Max abs error | Max rel error | Tol abs | Tol rel | Passed |",
            "|---|---|---|---|---|---|",
        ]
        for result in self.feature_results:
            lines.append(
                f"| {result.name} | {result.max_abs_error:.6g} | {result.max_rel_error:.6g} "
                f"| {result.tolerance_abs:g} | {result.tolerance_rel:g} "
                f"| {'yes' if result.passed else 'NO'} |"
            )
        return "\n".join(lines) + "\n"


def find_host_compiler() -> tuple[str, list[str]] | None:
    """Return (name, command prefix) for a host C compiler, or None."""
    for name in ("gcc", "clang"):
        path = shutil.which(name)
        if path:
            return name, [path]
    # MSVC: locate cl.exe through vswhere and use the vcvars environment.
    vswhere = Path(
        r"C:\Program Files (x86)\Microsoft Visual Studio\Installer\vswhere.exe"
    )
    if vswhere.is_file():
        try:
            completed = subprocess.run(  # noqa: S603 - fixed argument list
                [
                    str(vswhere),
                    "-latest",
                    "-products",
                    "*",
                    "-requires",
                    "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
                    "-property",
                    "installationPath",
                ],
                shell=False,
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            return None
        install = completed.stdout.strip()
        if install:
            vcvars = Path(install) / "VC" / "Auxiliary" / "Build" / "vcvars64.bat"
            if vcvars.is_file():
                return "msvc", [str(vcvars)]
    return None


def _msvc_compile(
    vcvars: str, sources: list[str], dll: Path, build_dir: Path
) -> subprocess.CompletedProcess:
    """Compile with MSVC inside a vcvars64 environment."""
    quoted_sources = " ".join(f'"{source}"' for source in sources)
    command = (
        f'call "{vcvars}" >nul 2>&1 && '
        f'cl /nologo /LD /W4 /WX /O2 /DTINYML_BUILD_DLL {quoted_sources} /Fe:"{dll}"'
    )
    return subprocess.run(  # noqa: S603 - fixed command string, no user input
        command,
        shell=True,
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )


def _build_shared_library(
    files: GeneratedFiles, build_dir: Path, compiler: tuple[str, list[str]]
) -> Path:
    name, command = compiler
    sources = [str(files.model), str(files.data), str(files.dsp_c)]
    if name == "msvc":
        dll = build_dir / "tinyml_model.dll"
        completed = _msvc_compile(command[0], sources, dll, build_dir)
        if completed.returncode != 0:
            raise ParityError(
                "MSVC compilation failed",
                code="PARITY_COMPILE_ERROR",
                context={"output": (completed.stdout + completed.stderr)[-2000:]},
            )
        return dll

    so = build_dir / ("tinyml_model.dylib" if name == "clang" else "tinyml_model.so")
    args = [
        *command,
        "-std=c99",
        "-Wall",
        "-Wextra",
        "-Werror",
        "-O2",
        "-shared",
        "-fPIC",
        *sources,
        "-o",
        str(so),
        "-lm",
    ]
    completed = subprocess.run(  # noqa: S603 - argument list, shell=False
        args, shell=False, capture_output=True, text=True, timeout=300, check=False
    )
    if completed.returncode != 0:
        raise ParityError(
            "C compilation failed",
            code="PARITY_COMPILE_ERROR",
            context={"output": (completed.stdout + completed.stderr)[-2000:]},
        )
    return so


def _load_library(path: Path) -> ctypes.CDLL:
    library = ctypes.CDLL(str(path))
    library.tinyml_pipeline_run.argtypes = [
        ctypes.POINTER(ctypes.c_float),
        ctypes.c_size_t,
        ctypes.c_size_t,
        ctypes.POINTER(ctypes.c_float),
        ctypes.c_size_t,
    ]
    library.tinyml_pipeline_run.restype = ctypes.c_int
    library.tinyml_dsp_extract_channel.argtypes = [
        ctypes.POINTER(ctypes.c_float),
        ctypes.c_size_t,
        ctypes.c_float,
        ctypes.POINTER(ctypes.c_float),
        ctypes.POINTER(ctypes.c_float),
    ]
    library.tinyml_dsp_extract_channel.restype = ctypes.c_int
    return library


def _call_c(
    library: ctypes.CDLL,
    window: list[list[float]],
    n_classes: int,
) -> tuple[int, list[float]]:
    n_samples = len(window)
    n_channels = len(window[0])
    flat = [value for row in window for value in row]
    window_array = (ctypes.c_float * len(flat))(*flat)
    scores = (ctypes.c_float * n_classes)()
    result = library.tinyml_pipeline_run(
        window_array, n_samples, n_channels, scores, n_classes
    )
    return result, list(scores)


def run_parity(
    files: GeneratedFiles,
    windows: list[list[list[float]]],
    python_features: list[list[float]],
    python_predictions: list[str],
    class_names: list[str],
    feature_names: list[str],
) -> ParityReport:
    """Compile the generated C and compare features and predictions."""
    compiler = find_host_compiler()
    if compiler is None:
        raise DependencyMissingError(
            "No host C compiler found (gcc, clang or MSVC)",
            code="DEPENDENCY_MISSING",
            context={"package": "host C compiler"},
        )

    # The build directory is kept for the process lifetime: Windows locks a loaded DLL,
    # so removing it inside a TemporaryDirectory context fails.
    build_dir = Path(tempfile.mkdtemp(prefix="tinyml_parity_"))
    library_path = _build_shared_library(files, build_dir, compiler)
    library = _load_library(library_path)

    report = ParityReport(compiler=compiler[0])
    feature_errors: dict[str, tuple[float, float]] = {
        name: (0.0, 0.0) for name in feature_names
    }
    band_edges = (ctypes.c_float * 5)(0.0, 100.0, 300.0, 700.0, 1500.0)

    for window, expected in zip(windows, python_features, strict=True):
        n_channels = len(window[0])
        per_channel = len(feature_names) // n_channels
        out = (ctypes.c_float * per_channel)()
        for channel in range(n_channels):
            channel_signal = (ctypes.c_float * len(window))(
                *[row[channel] for row in window]
            )
            library.tinyml_dsp_extract_channel(
                channel_signal, len(window), 1000.0, band_edges, out
            )
            for index in range(per_channel):
                name = feature_names[channel * per_channel + index]
                c_value = out[index]
                py_value = expected[channel * per_channel + index]
                abs_error = abs(c_value - py_value)
                rel_error = abs_error / max(abs(py_value), 1e-9)
                prev_abs, prev_rel = feature_errors[name]
                feature_errors[name] = (
                    max(prev_abs, abs_error),
                    max(prev_rel, rel_error),
                )

    for name in feature_names:
        abs_error, rel_error = feature_errors[name]
        base = name.split("_", 1)[1] if "_" in name else name
        tolerance = FEATURE_TOLERANCES.get(
            base, FEATURE_TOLERANCES["fft_band"] if "fft_band" in name else (1e-2, 1e-2)
        )
        passed = abs_error <= tolerance[0] or rel_error <= tolerance[1]
        report.feature_results.append(
            FeatureParity(
                name=name,
                max_abs_error=abs_error,
                max_rel_error=rel_error,
                tolerance_abs=tolerance[0],
                tolerance_rel=tolerance[1],
                passed=passed,
            )
        )

    agreements = 0
    for window, expected_label in zip(windows, python_predictions, strict=True):
        result, scores = _call_c(library, window, len(class_names))
        if result < 0:
            raise ParityError(
                f"C pipeline returned error {result}",
                code="PARITY_RUNTIME_ERROR",
            )
        predicted = class_names[result]
        if predicted == expected_label:
            agreements += 1
        else:
            ordered = sorted(scores, reverse=True)
            margin = ordered[0] - ordered[1] if len(ordered) > 1 else 0.0
            explained = margin <= MISMATCH_MARGIN_EPSILON
            report.mismatches.append(
                {
                    "expected": expected_label,
                    "predicted": predicted,
                    "margin": margin,
                    "explained": explained,
                }
            )
            if explained:
                report.explained_mismatches += 1
            else:
                report.unexplained_mismatches += 1

    report.class_agreement = agreements / len(windows) if windows else 0.0
    features_ok = all(r.passed for r in report.feature_results)
    report.passed = features_ok and report.unexplained_mismatches == 0
    report.status = "PASSED" if report.passed else "FAILED"
    return report

def write_parity_report(report: ParityReport, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "parity_report.json").write_text(
        json.dumps(report.to_dict(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (output_dir / "parity_report.md").write_text(report.to_markdown(), encoding="utf-8")
