"""Workflow graph domain models.

A workflow is a directed acyclic graph of nodes connected by typed ports. Node
definitions only describe configuration and ports; they never contain data-processing
algorithms (those live in engines in later phases).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from tinyml.core.exceptions import WorkflowError

WORKFLOW_SCHEMA_VERSION = 1

#: Schema versions this build can load. Extend when a migration path is added.
SUPPORTED_WORKFLOW_SCHEMA_VERSIONS: tuple[int, ...] = (1,)


def _require_mapping(data: Any, what: str) -> dict[str, Any]:
    """Return ``data`` as a mapping or raise a domain-level error."""
    if not isinstance(data, dict):
        raise WorkflowError(f"{what} must be a mapping", code="WORKFLOW_INVALID")
    return data


def _require_non_empty_str(data: dict[str, Any], key: str, what: str) -> str:
    """Return a required non-empty string field or raise a domain-level error."""
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise WorkflowError(
            f"{what} requires a non-empty string field '{key}'",
            code="WORKFLOW_INVALID",
            context={"field": key},
        )
    return value


def _optional_str(data: dict[str, Any], key: str, default: str, what: str) -> str:
    """Return an optional string field, validating its type when present."""
    value = data.get(key, default)
    if not isinstance(value, str):
        raise WorkflowError(
            f"{what} field '{key}' must be a string",
            code="WORKFLOW_INVALID",
            context={"field": key},
        )
    return value


class PortDataType(StrEnum):
    """Data type carried by a workflow port."""

    ANY = "any"
    DATASET = "dataset"
    TENSOR = "tensor"
    MODEL = "model"
    METRICS = "metrics"
    ARTIFACT = "artifact"


@dataclass(frozen=True)
class WorkflowPort:
    """Input or output port of a workflow node."""

    name: str
    data_type: PortDataType = PortDataType.ANY
    required: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "data_type": self.data_type.value,
            "required": self.required,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> WorkflowPort:
        data = _require_mapping(data, "Workflow port")
        name = _require_non_empty_str(data, "name", "Workflow port")
        raw_type = data.get("data_type", PortDataType.ANY.value)
        try:
            data_type = PortDataType(raw_type)
        except ValueError as exc:
            raise WorkflowError(
                f"Invalid port data type: {raw_type!r}",
                code="WORKFLOW_INVALID",
                context={"allowed": [t.value for t in PortDataType]},
            ) from exc
        return cls(
            name=name,
            data_type=data_type,
            required=bool(data.get("required", True)),
        )


@dataclass
class WorkflowNode:
    """A node in the workflow graph."""

    node_id: str
    node_type: str
    node_version: str = "1.0.0"
    label: str = ""
    input_ports: list[WorkflowPort] = field(default_factory=list)
    output_ports: list[WorkflowPort] = field(default_factory=list)
    configuration: dict[str, Any] = field(default_factory=dict)

    def input_port(self, name: str) -> WorkflowPort | None:
        return next((p for p in self.input_ports if p.name == name), None)

    def output_port(self, name: str) -> WorkflowPort | None:
        return next((p for p in self.output_ports if p.name == name), None)

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_id": self.node_id,
            "node_type": self.node_type,
            "node_version": self.node_version,
            "label": self.label,
            "input_ports": [p.to_dict() for p in self.input_ports],
            "output_ports": [p.to_dict() for p in self.output_ports],
            "configuration": self.configuration,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> WorkflowNode:
        data = _require_mapping(data, "Workflow node")
        node_id = _require_non_empty_str(data, "node_id", "Workflow node")
        node_type = _require_non_empty_str(data, "node_type", "Workflow node")
        input_ports_raw = data.get("input_ports", [])
        output_ports_raw = data.get("output_ports", [])
        if not isinstance(input_ports_raw, list) or not isinstance(output_ports_raw, list):
            raise WorkflowError(
                "Workflow node ports must be lists",
                code="WORKFLOW_INVALID",
                context={"node_id": node_id},
            )
        configuration = data.get("configuration", {})
        if not isinstance(configuration, dict):
            raise WorkflowError(
                "Workflow node configuration must be a mapping",
                code="WORKFLOW_INVALID",
                context={"node_id": node_id},
            )
        return cls(
            node_id=node_id,
            node_type=node_type,
            node_version=_optional_str(data, "node_version", "1.0.0", "Workflow node"),
            label=_optional_str(data, "label", "", "Workflow node"),
            input_ports=[WorkflowPort.from_dict(p) for p in input_ports_raw],
            output_ports=[WorkflowPort.from_dict(p) for p in output_ports_raw],
            configuration=configuration,
        )


@dataclass(frozen=True)
class WorkflowEdge:
    """Connection between an output port and an input port."""

    source_node: str
    source_port: str
    target_node: str
    target_port: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_node": self.source_node,
            "source_port": self.source_port,
            "target_node": self.target_node,
            "target_port": self.target_port,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> WorkflowEdge:
        data = _require_mapping(data, "Workflow edge")
        return cls(
            source_node=_require_non_empty_str(data, "source_node", "Workflow edge"),
            source_port=_require_non_empty_str(data, "source_port", "Workflow edge"),
            target_node=_require_non_empty_str(data, "target_node", "Workflow edge"),
            target_port=_require_non_empty_str(data, "target_port", "Workflow edge"),
        )


@dataclass
class Workflow:
    """Workflow entity: graph plus metadata."""

    workflow_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    name: str = ""
    description: str = ""
    schema_version: int = WORKFLOW_SCHEMA_VERSION
    nodes: list[WorkflowNode] = field(default_factory=list)
    edges: list[WorkflowEdge] = field(default_factory=list)

    def node(self, node_id: str) -> WorkflowNode | None:
        return next((n for n in self.nodes if n.node_id == node_id), None)

    def add_node(self, node: WorkflowNode) -> None:
        self.nodes.append(node)

    def add_edge(self, edge: WorkflowEdge) -> None:
        self.edges.append(edge)

    def to_dict(self) -> dict[str, Any]:
        return {
            "workflow_id": self.workflow_id,
            "name": self.name,
            "description": self.description,
            "schema_version": self.schema_version,
            "nodes": [n.to_dict() for n in self.nodes],
            "edges": [e.to_dict() for e in self.edges],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Workflow:
        data = _require_mapping(data, "Workflow")

        raw_version = data.get("schema_version", WORKFLOW_SCHEMA_VERSION)
        try:
            version = int(raw_version)
        except (TypeError, ValueError) as exc:
            raise WorkflowError(
                f"Invalid workflow schema version: {raw_version!r}",
                code="WORKFLOW_SCHEMA_UNSUPPORTED",
            ) from exc
        if version not in SUPPORTED_WORKFLOW_SCHEMA_VERSIONS:
            raise WorkflowError(
                f"Unsupported workflow schema version: {version}",
                code="WORKFLOW_SCHEMA_UNSUPPORTED",
                context={"supported": list(SUPPORTED_WORKFLOW_SCHEMA_VERSIONS)},
            )

        nodes_raw = data.get("nodes", [])
        edges_raw = data.get("edges", [])
        if not isinstance(nodes_raw, list) or not isinstance(edges_raw, list):
            raise WorkflowError("Workflow nodes and edges must be lists", code="WORKFLOW_INVALID")

        workflow_id = data.get("workflow_id")
        if workflow_id is not None and (
            not isinstance(workflow_id, str) or not workflow_id.strip()
        ):
            raise WorkflowError(
                "Workflow id must be a non-empty string",
                code="WORKFLOW_INVALID",
                context={"field": "workflow_id"},
            )

        return cls(
            workflow_id=workflow_id or uuid.uuid4().hex,
            name=_optional_str(data, "name", "", "Workflow"),
            description=_optional_str(data, "description", "", "Workflow"),
            schema_version=version,
            nodes=[WorkflowNode.from_dict(n) for n in nodes_raw],
            edges=[WorkflowEdge.from_dict(e) for e in edges_raw],
        )
