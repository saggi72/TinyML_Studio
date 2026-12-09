"""Workflow use cases: create, validate and persist workflows."""

from __future__ import annotations

from pathlib import Path

from tinyml.core.events.event_bus import EventBus
from tinyml.core.events.event_types import EventType
from tinyml.domain.workflow.graph import Workflow
from tinyml.domain.workflow.serializer import WorkflowSerializer
from tinyml.domain.workflow.validation import ValidationReport, validate_workflow
from tinyml.infrastructure.storage.atomic_file import atomic_write_text


class WorkflowService:
    """Coordinates workflow validation and persistence."""

    def __init__(self, serializer: WorkflowSerializer, event_bus: EventBus) -> None:
        self._serializer = serializer
        self._event_bus = event_bus

    def create(self, name: str, description: str = "") -> Workflow:
        workflow = Workflow(name=name, description=description)
        self._event_bus.emit(
            EventType.WORKFLOW_CREATED,
            {"workflow_id": workflow.workflow_id, "name": workflow.name},
            source="workflow_service",
        )
        return workflow

    def validate(self, workflow: Workflow) -> ValidationReport:
        report = validate_workflow(workflow)
        self._event_bus.emit(
            EventType.WORKFLOW_VALIDATED,
            {"workflow_id": workflow.workflow_id, "valid": report.is_valid},
            source="workflow_service",
        )
        return report

    def save(self, workflow: Workflow, path: Path) -> None:
        """Validate, then persist the workflow as JSON."""
        report = self.validate(workflow)
        report.raise_if_invalid()
        atomic_write_text(path, self._serializer.serialize(workflow))

    def load(self, path: Path) -> Workflow:
        """Load a workflow from disk and validate it."""
        workflow = self._serializer.deserialize(path.read_text(encoding="utf-8"))
        report = self.validate(workflow)
        report.raise_if_invalid()
        return workflow
