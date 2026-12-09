"""Quick manual check of the VS1-A pipeline across model kinds."""

import pathlib
import tempfile

from tinyml.application.pipeline.runner import run_pipeline
from tinyml.domain.pipeline import FeatureSpec, ModelKind, ModelSpec, PipelineSpec, WindowSpec
from tinyml.infrastructure.datasets.synthetic import generate_synthetic_dataset

tmp = pathlib.Path(tempfile.mkdtemp())
ds = generate_synthetic_dataset(tmp / "ds", seed=42, sessions_per_class=4, samples_per_session=1024)

cases = [
    (ModelKind.DECISION_TREE, {"max_depth": 6}),
    (ModelKind.RANDOM_FOREST, {"n_estimators": 15, "max_depth": 6}),
    (ModelKind.LOGISTIC_REGRESSION, {"max_iter": 500}),
]

for kind, hp in cases:
    spec = PipelineSpec(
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
    result = run_pipeline(spec, list(ds.files), tmp / f"out_{kind.value}")
    feats = result.parity.get("feature_results", [])
    max_err = max((f["max_abs_error"] for f in feats), default=0.0)
    print(
        f"{kind.value}: acc={result.metrics.get('accuracy', 0):.3f} "
        f"json={result.metrics.get('json_roundtrip_agreement', 0):.3f} "
        f"parity={result.parity.get('status')} "
        f"agree={result.parity.get('class_agreement', 0):.3f} "
        f"maxfeat={max_err:.2e} "
        f"flash={result.resource_estimate.get('flash_data_bytes')}"
    )
