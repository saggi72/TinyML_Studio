"""Check reproducibility and both variants (VS1-B B1 gate)."""

import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from tinyml.adapters.firmware.build import build_firmware, check_reproducibility  # noqa: E402
from tinyml.adapters.firmware.generator import generate_firmware_package  # noqa: E402
from tinyml.adapters.firmware.static_analysis import analyse_build  # noqa: E402
from tinyml.application.pipeline.runner import run_pipeline  # noqa: E402
from tinyml.domain.pipeline import (  # noqa: E402
    FeatureSpec,
    ModelKind,
    ModelSpec,
    PipelineSpec,
    WindowSpec,
    extract_window_features,
    group_split,
    make_windows,
)
from tinyml.infrastructure.datasets.synthetic import generate_synthetic_dataset  # noqa: E402
from tinyml.infrastructure.importing.readers.csv_reader import CsvReader  # noqa: E402

tmp = pathlib.Path(tempfile.mkdtemp())
ds = generate_synthetic_dataset(tmp / "ds", seed=42, sessions_per_class=2, samples_per_session=512)
spec = PipelineSpec(
    dataset_version_id="s",
    window=WindowSpec(
        window_length=256,
        hop_length=128,
        sample_rate_hz=1000.0,
        channels=("channel_a", "channel_b"),
    ),
    features=FeatureSpec(),
    model=ModelSpec(kind=ModelKind.DECISION_TREE, hyperparameters={"max_depth": 6}),
    seed=42,
)
result = run_pipeline(spec, list(ds.files), tmp / "out")

reader = CsvReader(
    timestamp_column="timestamp",
    label_column="label",
    group_column="session",
    sample_rate_hz=1000.0,
)
from tinyml.domain.importing.reader import ReadRequest  # noqa: E402

rows = []
for path in ds.files:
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

package = generate_firmware_package(
    tmp / "out",
    vectors,
    artifact_hash="abc123",
    spec_hash=spec.spec_hash(),
    generated_src=result.generated_dir,
)

for variant in ("O2", "Os"):
    build = build_firmware(package, variant=variant)
    if build.ok:
        size_text = build.log.split("$ size\n")[-1]
        report = analyse_build(size_text)
        print(
            f"{variant}: OK elf={build.elf_sha256[:12]} "
            f"text={report.sections.text} data={report.sections.data} "
            f"bss={report.sections.bss} flash={report.sections.flash_total} "
            f"ram={report.sections.ram_total}"
        )
    else:
        print(f"{variant}: FAILED {build.error}")

repro = check_reproducibility(package, variant="O2")
print("reproducible:", repro["reproducible"])
if not repro["reproducible"]:
    print("  differences:", repro.get("differences"))
