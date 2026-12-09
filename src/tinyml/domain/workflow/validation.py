"""Workflow graph validation.

Validation covers structural integrity (IDs, endpoints, ports, duplicates) and basic
port type compatibility. Cycle detection uses NetworkX.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import networkx as nx

from tinyml.core.exceptions import WorkflowError
from tinyml.domain.workflow.graph import PortDataType, Workflow


@dataclass
class ValidationIssue:
    """A single validation problem."""

    code: str
    message: str
    node_id: str | None = None
    edge: tuple[str, str, str, str] | None = None


@dataclass
class ValidationReport:
    """Result of workflow validation."""

    issues: list[ValidationIssue] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return not self.issues

    def raise_if_invalid(self) -> None:
        if self.issues:
            summary = "; ".join(f"[{i.code}] {i.message}" for i in self.issues)
            raise WorkflowError(f"Workflow validation failed: {summary}")


def _types_compatible(source: PortDataType, target: PortDataType) -> bool:
    return (
        source == target
        or source == PortDataType.ANY
        or target == PortDataType.ANY
    )


def validate_workflow(workflow: Workflow) -> ValidationReport:
    """Validate a workflow graph and return all detected issues."""
    report = ValidationReport()

    # Duplicate node IDs
    seen_nodes: set[str] = set()
    for node in workflow.nodes:
        if node.node_id in seen_nodes:
            report.issues.append(
                ValidationIssue(
                    code="DUPLICATE_NODE_ID",
                    message=f"Duplicate node id: {node.node_id}",
                    node_id=node.node_id,
                )
            )
        seen_nodes.add(node.node_id)

    # Duplicate edges
    seen_edges: set[tuple[str, str, str, str]] = set()
    for edge in workflow.edges:
        key = (edge.source_node, edge.source_port, edge.target_node, edge.target_port)
        if key in seen_edges:
            report.issues.append(
                ValidationIssue(
                    code="DUPLICATE_EDGE",
                    message=f"Duplicate edge: {key}",
                    edge=key,
                )
            )
        seen_edges.add(key)

    # Edge endpoints and port existence/type compatibility
    for edge in workflow.edges:
        key = (edge.source_node, edge.source_port, edge.target_node, edge.target_port)
        source = workflow.node(edge.source_node)
        target = workflow.node(edge.target_node)
        if source is None:
            report.issues.append(
                ValidationIssue(
                    code="MISSING_SOURCE_NODE",
                    message=f"Edge references missing source node: {edge.source_node}",
                    edge=key,
                )
            )
            continue
        if target is None:
            report.issues.append(
                ValidationIssue(
                    code="MISSING_TARGET_NODE",
                    message=f"Edge references missing target node: {edge.target_node}",
                    edge=key,
                )
            )
            continue

        source_port = source.output_port(edge.source_port)
        target_port = target.input_port(edge.target_port)
        if source_port is None:
            report.issues.append(
                ValidationIssue(
                    code="MISSING_SOURCE_PORT",
                    message=f"Node {source.node_id} has no output port {edge.source_port}",
                    edge=key,
                )
            )
        if target_port is None:
            report.issues.append(
                ValidationIssue(
                    code="MISSING_TARGET_PORT",
                    message=f"Node {target.node_id} has no input port {edge.target_port}",
                    edge=key,
                )
            )
        if (
            source_port is not None
            and target_port is not None
            and not _types_compatible(source_port.data_type, target_port.data_type)
        ):
            report.issues.append(
                ValidationIssue(
                    code="PORT_TYPE_MISMATCH",
                    message=(
                        f"Port type mismatch: {source.node_id}.{source_port.name} "
                        f"({source_port.data_type.value}) -> "
                        f"{target.node_id}.{target_port.name} ({target_port.data_type.value})"
                    ),
                    edge=key,
                )
            )

    # Cycle detection
    graph = nx.DiGraph()
    graph.add_nodes_from(n.node_id for n in workflow.nodes)
    graph.add_edges_from((e.source_node, e.target_node) for e in workflow.edges)
    try:
        cycle = nx.find_cycle(graph)
    except nx.NetworkXNoCycle:
        cycle = []
    if cycle:
        path = " -> ".join(edge[0] for edge in cycle)
        report.issues.append(
            ValidationIssue(code="CYCLE_DETECTED", message=f"Workflow contains a cycle: {path}")
        )

    return report
