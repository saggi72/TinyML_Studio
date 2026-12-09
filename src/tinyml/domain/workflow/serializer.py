"""Workflow serializer contract (implemented in the adapters layer)."""

from __future__ import annotations

from abc import ABC, abstractmethod

from tinyml.domain.workflow.graph import Workflow


class WorkflowSerializer(ABC):
    """Serialization contract for workflows."""

    @abstractmethod
    def serialize(self, workflow: Workflow) -> str:
        """Serialize a workflow to text."""

    @abstractmethod
    def deserialize(self, text: str) -> Workflow:
        """Deserialize a workflow from text. Raises :class:`WorkflowError` on bad input."""
