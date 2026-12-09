"""Compile generated C with arm-none-eabi-gcc using strict warning flags (VS1-A.1 F5)."""

import pathlib
import subprocess
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from tinyml.application.pipeline.runner import run_pipeline  # noqa: E402
from tinyml.domain.pipeline import (  # noqa: E402
    FeatureSpec,
    ModelKind,
    ModelSpec,
    PipelineSpec,
    WindowSpec,
)
from tinyml.infrastructure.datasets.synthetic import generate_synthetic_dataset  # noqa: E402

GCC = r"C:\tools\bin\arm-none-eabi-gcc.exe"
FLAGS = [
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
]

tmp = pathlib.Path(tempfile.mkdtemp())
ds = generate_synthetic_dataset(tmp / "ds", seed=42, sessions_per_class=2, samples_per_session=512)

for kind, hp in [
    (ModelKind.DECISION_TREE, {"max_depth": 6}),
    (ModelKind.RANDOM_FOREST, {"n_estimators": 10, "max_depth": 5}),
    (ModelKind.LOGISTIC_REGRESSION, {"max_iter": 300}),
]:
    spec = PipelineSpec(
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
    out = tmp / f"out_{kind.value}"
    run_pipeline(spec, list(ds.files), out)
    src = out / "src"
    failures = []
    for name in ("tinyml_dsp.c", "tinyml_model.c", "tinyml_model_data.c"):
        completed = subprocess.run(
            [GCC, *FLAGS, "-c", str(src / name), "-o", str(tmp / f"{kind.value}_{name}.o")],
            capture_output=True,
            text=True,
            check=False,
        )
        if completed.returncode != 0:
            failures.append((name, completed.stderr[:600]))
    status = "CLEAN" if not failures else "FAILED"
    print(f"{kind.value}: {status}")
    for name, err in failures:
        print(f"  {name}:\n{err}")
