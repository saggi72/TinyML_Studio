"""Model lifecycle state machine and versioning."""

from __future__ import annotations

from enum import StrEnum

from tinyml.core.exceptions import ModelArtifactError


class ModelLifecycle(StrEnum):
    """Lifecycle state of a model artifact."""

    CREATED = "CREATED"
    INSPECTED = "INSPECTED"
    VALIDATED = "VALIDATED"
    EVALUATED = "EVALUATED"
    DEPLOYMENT_READY = "DEPLOYMENT_READY"
    INVALID = "INVALID"
    INSPECTION_FAILED = "INSPECTION_FAILED"
    VALIDATION_FAILED = "VALIDATION_FAILED"
    EVALUATION_FAILED = "EVALUATION_FAILED"
    DEPRECATED = "DEPRECATED"
    ARCHIVED = "ARCHIVED"

    @property
    def is_terminal(self) -> bool:
        return self in (
            ModelLifecycle.DEPRECATED,
            ModelLifecycle.ARCHIVED,
        )


#: Allowed transitions. The happy path is not strictly linear: a model may be imported
#: directly into any non-terminal state when its provenance is known.
VALID_TRANSITIONS: dict[ModelLifecycle, frozenset[ModelLifecycle]] = {
    ModelLifecycle.CREATED: frozenset(
        {
            ModelLifecycle.INSPECTED,
            ModelLifecycle.INSPECTION_FAILED,
            ModelLifecycle.INVALID,
            ModelLifecycle.ARCHIVED,
        }
    ),
    ModelLifecycle.INSPECTED: frozenset(
        {
            ModelLifecycle.VALIDATED,
            ModelLifecycle.VALIDATION_FAILED,
            ModelLifecycle.INVALID,
            ModelLifecycle.ARCHIVED,
        }
    ),
    ModelLifecycle.VALIDATED: frozenset(
        {
            ModelLifecycle.EVALUATED,
            ModelLifecycle.EVALUATION_FAILED,
            ModelLifecycle.DEPLOYMENT_READY,
            ModelLifecycle.ARCHIVED,
        }
    ),
    ModelLifecycle.EVALUATED: frozenset(
        {ModelLifecycle.DEPLOYMENT_READY, ModelLifecycle.ARCHIVED}
    ),
    ModelLifecycle.DEPLOYMENT_READY: frozenset(
        {ModelLifecycle.DEPRECATED, ModelLifecycle.ARCHIVED}
    ),
    ModelLifecycle.INVALID: frozenset({ModelLifecycle.ARCHIVED}),
    ModelLifecycle.INSPECTION_FAILED: frozenset(
        {ModelLifecycle.INSPECTED, ModelLifecycle.INVALID, ModelLifecycle.ARCHIVED}
    ),
    ModelLifecycle.VALIDATION_FAILED: frozenset(
        {ModelLifecycle.VALIDATED, ModelLifecycle.INVALID, ModelLifecycle.ARCHIVED}
    ),
    ModelLifecycle.EVALUATION_FAILED: frozenset(
        {ModelLifecycle.EVALUATED, ModelLifecycle.INVALID, ModelLifecycle.ARCHIVED}
    ),
    ModelLifecycle.DEPRECATED: frozenset({ModelLifecycle.ARCHIVED}),
    ModelLifecycle.ARCHIVED: frozenset(),
}


def validate_lifecycle_transition(current: ModelLifecycle, target: ModelLifecycle) -> None:
    """Raise when ``current -> target`` is not allowed."""
    if current.is_terminal:
        raise ModelArtifactError(
            f"Terminal model lifecycle {current.value} cannot transition to {target.value}",
            code="MODEL_LIFECYCLE_TERMINAL",
            context={"current": current.value, "target": target.value},
        )
    if target not in VALID_TRANSITIONS[current]:
        raise ModelArtifactError(
            f"Invalid model lifecycle transition: {current.value} -> {target.value}",
            code="MODEL_LIFECYCLE_INVALID",
            context={
                "current": current.value,
                "target": target.value,
                "allowed": sorted(s.value for s in VALID_TRANSITIONS[current]),
            },
        )
