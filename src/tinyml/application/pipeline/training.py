"""Classical ML training with explicit JSON model export (no pickle, no joblib).

scikit-learn is an optional dependency: importing this module does not import sklearn.
Training functions import it lazily and raise ``DEPENDENCY_MISSING`` when absent.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from tinyml.core.exceptions import TinyMLException
from tinyml.domain.pipeline.spec import ModelKind, ModelSpec

MODEL_JSON_SCHEMA_VERSION = 1


class TrainingError(TinyMLException):
    """Training failure."""

    default_code = "TRAINING_ERROR"


class DependencyMissingError(TrainingError):
    """Optional dependency is not installed."""

    default_code = "DEPENDENCY_MISSING"


class TrainingStatus(StrEnum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


@dataclass
class TrainingResult:
    """Outcome of one training run."""

    model_kind: ModelKind
    model_json: dict[str, Any]
    metrics: dict[str, Any]
    class_names: tuple[str, ...]
    feature_names: tuple[str, ...]
    normalization: dict[str, Any]
    seed: int
    status: TrainingStatus = TrainingStatus.COMPLETED

    def artifact_hash(self) -> str:
        """Deterministic hash of the exported model JSON."""
        payload = json.dumps(self.model_json, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _require_sklearn() -> Any:
    try:
        import sklearn  # noqa: F401
    except ImportError as exc:
        raise DependencyMissingError(
            "scikit-learn is required for training (optional dependency)",
            code="DEPENDENCY_MISSING",
            context={"package": "scikit-learn"},
        ) from exc
    return sklearn


def _build_estimator(spec: ModelSpec, seed: int) -> Any:
    _require_sklearn()
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.neural_network import MLPClassifier
    from sklearn.tree import DecisionTreeClassifier

    params = spec.hyperparameters
    if spec.kind == ModelKind.DECISION_TREE:
        return DecisionTreeClassifier(
            max_depth=int(params.get("max_depth", 6)),
            random_state=seed,
        )
    if spec.kind == ModelKind.RANDOM_FOREST:
        return RandomForestClassifier(
            n_estimators=int(params.get("n_estimators", 25)),
            max_depth=int(params.get("max_depth", 8)),
            random_state=seed,
            n_jobs=1,
        )
    if spec.kind == ModelKind.LOGISTIC_REGRESSION:
        return LogisticRegression(
            max_iter=int(params.get("max_iter", 500)),
            random_state=seed,
        )
    if spec.kind == ModelKind.MLP:
        hidden = tuple(params.get("hidden_layers", (16, 8)))
        return MLPClassifier(
            hidden_layer_sizes=hidden,
            activation="relu",
            max_iter=int(params.get("max_iter", 500)),
            random_state=seed,
        )
    raise TrainingError(
        f"Unsupported model kind: {spec.kind.value}",
        code="TRAINING_MODEL_UNSUPPORTED",
    )


def _export_tree(model: Any, class_names: list[str]) -> dict[str, Any]:
    tree = model.tree_
    return {
        "schema_version": MODEL_JSON_SCHEMA_VERSION,
        "kind": "decision_tree",
        "class_names": class_names,
        "feature": tree.feature.tolist(),
        "threshold": tree.threshold.tolist(),
        "left": tree.children_left.tolist(),
        "right": tree.children_right.tolist(),
        "value": tree.value.reshape(tree.value.shape[0], -1).tolist(),
    }


def _export_forest(model: Any, class_names: list[str]) -> dict[str, Any]:
    trees = []
    for estimator in model.estimators_:
        tree = estimator.tree_
        trees.append(
            {
                "feature": tree.feature.tolist(),
                "threshold": tree.threshold.tolist(),
                "left": tree.children_left.tolist(),
                "right": tree.children_right.tolist(),
                "value": tree.value.reshape(tree.value.shape[0], -1).tolist(),
            }
        )
    return {
        "schema_version": MODEL_JSON_SCHEMA_VERSION,
        "kind": "random_forest",
        "class_names": class_names,
        "trees": trees,
    }


def _export_linear(model: Any, class_names: list[str]) -> dict[str, Any]:
    return {
        "schema_version": MODEL_JSON_SCHEMA_VERSION,
        "kind": "logistic_regression",
        "class_names": class_names,
        "coef": model.coef_.tolist(),
        "intercept": model.intercept_.tolist(),
    }


def _export_mlp(model: Any, class_names: list[str]) -> dict[str, Any]:
    return {
        "schema_version": MODEL_JSON_SCHEMA_VERSION,
        "kind": "mlp",
        "class_names": class_names,
        "activation": "relu",
        "coefs": [w.tolist() for w in model.coefs_],
        "intercepts": [b.tolist() for b in model.intercepts_],
    }


def export_model_json(model: Any, spec: ModelSpec, class_names: list[str]) -> dict[str, Any]:
    """Export a fitted estimator to an explicit JSON structure."""
    if spec.kind == ModelKind.DECISION_TREE:
        return _export_tree(model, class_names)
    if spec.kind == ModelKind.RANDOM_FOREST:
        return _export_forest(model, class_names)
    if spec.kind == ModelKind.LOGISTIC_REGRESSION:
        return _export_linear(model, class_names)
    if spec.kind == ModelKind.MLP:
        return _export_mlp(model, class_names)
    raise TrainingError(
        f"Unsupported model kind: {spec.kind.value}",
        code="TRAINING_MODEL_UNSUPPORTED",
    )


def _metrics(y_true: list[str], y_pred: list[str], class_names: list[str]) -> dict[str, Any]:
    from sklearn.metrics import (
        accuracy_score,
        confusion_matrix,
        f1_score,
        precision_recall_fscore_support,
    )

    precision, recall, f1, support = precision_recall_fscore_support(
        y_true, y_pred, labels=class_names, zero_division=0
    )
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "macro_f1": float(f1_score(y_true, y_pred, average="macro", zero_division=0)),
        "per_class": {
            name: {
                "precision": float(precision[i]),
                "recall": float(recall[i]),
                "f1": float(f1[i]),
                "support": int(support[i]),
            }
            for i, name in enumerate(class_names)
        },
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=class_names).tolist(),
        "class_names": class_names,
    }


def train_model(
    spec: ModelSpec,
    x_train: list[list[float]],
    y_train: list[str],
    x_test: list[list[float]],
    y_test: list[str],
    *,
    seed: int = 42,
    feature_names: tuple[str, ...] = (),
    normalization: dict[str, Any] | None = None,
) -> TrainingResult:
    """Train one model, evaluate on the held-out split and export JSON."""
    _require_sklearn()
    class_names = sorted(set(y_train) | set(y_test))
    estimator = _build_estimator(spec, seed)
    estimator.fit(x_train, y_train)
    predictions = estimator.predict(x_test)

    model_json = export_model_json(estimator, spec, class_names)
    metrics = _metrics(y_test, list(predictions), class_names)
    return TrainingResult(
        model_kind=spec.kind,
        model_json=model_json,
        metrics=metrics,
        class_names=tuple(class_names),
        feature_names=feature_names,
        normalization=normalization or {},
        seed=seed,
    )


def predict_from_json(model_json: dict[str, Any], features: list[float]) -> str:
    """Predict with the exported JSON model in pure Python (no sklearn)."""
    kind = model_json["kind"]
    class_names = model_json["class_names"]
    if kind == "decision_tree":
        index = _tree_predict(model_json, features)
        return class_names[index]
    if kind == "random_forest":
        votes = [0] * len(class_names)
        for tree in model_json["trees"]:
            votes[_tree_predict(tree, features)] += 1
        return class_names[max(range(len(votes)), key=lambda i: (votes[i], -i))]
    if kind == "logistic_regression":
        scores = _linear_scores(model_json, features)
        return class_names[max(range(len(scores)), key=lambda i: scores[i])]
    if kind == "mlp":
        scores = _mlp_scores(model_json, features)
        return class_names[max(range(len(scores)), key=lambda i: scores[i])]
    raise TrainingError(f"Unsupported model JSON kind: {kind}", code="TRAINING_MODEL_UNSUPPORTED")


def _tree_predict(tree: dict[str, Any], features: list[float]) -> int:
    node = 0
    while tree["left"][node] != -1:
        if features[tree["feature"][node]] <= tree["threshold"][node]:
            node = tree["left"][node]
        else:
            node = tree["right"][node]
    values = tree["value"][node]
    return max(range(len(values)), key=lambda i: values[i])


def _linear_scores(model_json: dict[str, Any], features: list[float]) -> list[float]:
    coef = model_json["coef"]
    intercept = model_json["intercept"]
    if isinstance(coef[0], list):
        return [
            sum(w * x for w, x in zip(row, features, strict=True)) + b
            for row, b in zip(coef, intercept, strict=True)
        ]
    return [sum(w * x for w, x in zip(coef, features, strict=True)) + intercept[0]]


def _mlp_scores(model_json: dict[str, Any], features: list[float]) -> list[float]:
    activations = list(features)
    coefs = model_json["coefs"]
    intercepts = model_json["intercepts"]
    for layer, (weights, biases) in enumerate(zip(coefs, intercepts, strict=True)):
        outputs = []
        for row, bias in zip(weights, biases, strict=True):
            total = sum(w * a for w, a in zip(row, activations, strict=True)) + bias
            outputs.append(max(0.0, total) if layer < len(coefs) - 1 else total)
        activations = outputs
    return activations


def predict_batch_from_json(
    model_json: dict[str, Any], rows: list[list[float]]
) -> list[str]:
    return [predict_from_json(model_json, row) for row in rows]
