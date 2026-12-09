"""JSON workflow serializer."""

from __future__ import annotations

import json

from tinyml.core.exceptions import WorkflowError
from tinyml.domain.workflow.graph import Workflow
from tinyml.domain.workflow.serializer import WorkflowSerializer


class JsonWorkflowSerializer(WorkflowSerializer):
    """Serializes workflows to indented JSON."""

    def serialize(self, workflow: Workflow) -> str:
        return json.dumps(workflow.to_dict(), indent=2, ensure_ascii=False) + "\n"

    def deserialize(self, text: str) -> Workflow:
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise WorkflowError(
                "Invalid workflow JSON",
                code="WORKFLOW_PARSE_ERROR",
                context={"error": str(exc)},
            ) from exc
        if not isinstance(data, dict):
            raise WorkflowError("Workflow JSON root must be an object", code="WORKFLOW_INVALID")
        try:
            return Workflow.from_dict(data)
        except (KeyError, ValueError, TypeError) as exc:
            raise WorkflowError(
                "Invalid workflow structure",
                code="WORKFLOW_INVALID",
                context={"error": str(exc)},
            ) from exc
