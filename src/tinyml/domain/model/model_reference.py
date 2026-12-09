"""Model reference: a pointer to a trained model artifact."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ModelReference:
    """Immutable reference to a model stored in the project model registry."""

    model_id: str
    name: str
    relative_path: str
    framework: str = "unknown"
    version: str = "0.0.0"
    metadata: dict[str, Any] = field(default_factory=dict)
