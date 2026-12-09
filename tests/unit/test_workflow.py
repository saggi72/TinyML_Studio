"""Unit tests for workflow graph foundation."""

from __future__ import annotations

import pytest

from tinyml.adapters.workflow.json_serializer import JsonWorkflowSerializer
from tinyml.core.exceptions import WorkflowError
from tinyml.domain.workflow.graph import (
    PortDataType,
    Workflow,
    WorkflowEdge,
    WorkflowNode,
    WorkflowPort,
)
from tinyml.domain.workflow.validation import validate_workflow


def _node(node_id: str, inputs=(), outputs=()) -> WorkflowNode:  # noqa: ANN001
    return WorkflowNode(
        node_id=node_id,
        node_type="demo",
        input_ports=list(inputs),
        output_ports=list(outputs),
    )


def _valid_workflow() -> Workflow:
    workflow = Workflow(name="demo")
    workflow.add_node(_node("a", outputs=[WorkflowPort("out", PortDataType.DATASET)]))
    workflow.add_node(_node("b", inputs=[WorkflowPort("in", PortDataType.DATASET)]))
    workflow.add_edge(WorkflowEdge("a", "out", "b", "in"))
    return workflow


def test_valid_graph_passes() -> None:
    report = validate_workflow(_valid_workflow())
    assert report.is_valid


def test_duplicate_node_id_detected() -> None:
    workflow = Workflow(name="demo")
    workflow.add_node(_node("a"))
    workflow.add_node(_node("a"))

    report = validate_workflow(workflow)

    assert not report.is_valid
    assert any(i.code == "DUPLICATE_NODE_ID" for i in report.issues)


def test_missing_edge_endpoint_detected() -> None:
    workflow = Workflow(name="demo")
    workflow.add_node(_node("a", outputs=[WorkflowPort("out")]))
    workflow.add_edge(WorkflowEdge("a", "out", "missing", "in"))

    report = validate_workflow(workflow)

    assert any(i.code == "MISSING_TARGET_NODE" for i in report.issues)


def test_missing_port_detected() -> None:
    workflow = Workflow(name="demo")
    workflow.add_node(_node("a"))
    workflow.add_node(_node("b"))
    workflow.add_edge(WorkflowEdge("a", "out", "b", "in"))

    report = validate_workflow(workflow)

    codes = {i.code for i in report.issues}
    assert "MISSING_SOURCE_PORT" in codes
    assert "MISSING_TARGET_PORT" in codes


def test_port_type_mismatch_detected() -> None:
    workflow = Workflow(name="demo")
    workflow.add_node(_node("a", outputs=[WorkflowPort("out", PortDataType.MODEL)]))
    workflow.add_node(_node("b", inputs=[WorkflowPort("in", PortDataType.DATASET)]))
    workflow.add_edge(WorkflowEdge("a", "out", "b", "in"))

    report = validate_workflow(workflow)

    assert any(i.code == "PORT_TYPE_MISMATCH" for i in report.issues)


def test_any_port_type_is_compatible() -> None:
    workflow = Workflow(name="demo")
    workflow.add_node(_node("a", outputs=[WorkflowPort("out", PortDataType.ANY)]))
    workflow.add_node(_node("b", inputs=[WorkflowPort("in", PortDataType.MODEL)]))
    workflow.add_edge(WorkflowEdge("a", "out", "b", "in"))

    assert validate_workflow(workflow).is_valid


def test_duplicate_edge_detected() -> None:
    workflow = _valid_workflow()
    workflow.add_edge(WorkflowEdge("a", "out", "b", "in"))

    report = validate_workflow(workflow)

    assert any(i.code == "DUPLICATE_EDGE" for i in report.issues)


def test_cycle_detected() -> None:
    workflow = Workflow(name="demo")
    workflow.add_node(_node("a", inputs=[WorkflowPort("in")], outputs=[WorkflowPort("out")]))
    workflow.add_node(_node("b", inputs=[WorkflowPort("in")], outputs=[WorkflowPort("out")]))
    workflow.add_edge(WorkflowEdge("a", "out", "b", "in"))
    workflow.add_edge(WorkflowEdge("b", "out", "a", "in"))

    report = validate_workflow(workflow)

    assert any(i.code == "CYCLE_DETECTED" for i in report.issues)


def test_serialize_deserialize_roundtrip() -> None:
    serializer = JsonWorkflowSerializer()
    workflow = _valid_workflow()

    restored = serializer.deserialize(serializer.serialize(workflow))

    assert restored.workflow_id == workflow.workflow_id
    assert restored.name == workflow.name
    assert len(restored.nodes) == 2
    assert len(restored.edges) == 1
    assert validate_workflow(restored).is_valid


def test_deserialize_invalid_json_raises() -> None:
    with pytest.raises(WorkflowError, match="Invalid workflow JSON"):
        JsonWorkflowSerializer().deserialize("{broken")


def test_raise_if_invalid() -> None:
    workflow = Workflow(name="demo")
    workflow.add_node(_node("a"))
    workflow.add_node(_node("a"))

    with pytest.raises(WorkflowError, match="validation failed"):
        validate_workflow(workflow).raise_if_invalid()


# -- DEF-02 remediation: schema validation on deserialization -----------------


def test_from_dict_rejects_missing_node_id() -> None:
    with pytest.raises(WorkflowError, match="node_id"):
        Workflow.from_dict({"schema_version": 1, "nodes": [{"node_type": "x"}]})


def test_from_dict_rejects_missing_node_type() -> None:
    with pytest.raises(WorkflowError, match="node_type"):
        Workflow.from_dict({"schema_version": 1, "nodes": [{"node_id": "a"}]})


def test_from_dict_rejects_missing_edge_field() -> None:
    with pytest.raises(WorkflowError, match="target_port"):
        Workflow.from_dict(
            {
                "schema_version": 1,
                "edges": [
                    {"source_node": "a", "source_port": "out", "target_node": "b"}
                ],
            }
        )


def test_from_dict_rejects_unsupported_schema_version() -> None:
    with pytest.raises(WorkflowError, match="Unsupported workflow schema version"):
        Workflow.from_dict({"schema_version": 999})


def test_from_dict_rejects_non_integer_schema_version() -> None:
    with pytest.raises(WorkflowError, match="Invalid workflow schema version"):
        Workflow.from_dict({"schema_version": "abc"})


def test_from_dict_rejects_invalid_port_data_type() -> None:
    with pytest.raises(WorkflowError, match="Invalid port data type"):
        Workflow.from_dict(
            {
                "schema_version": 1,
                "nodes": [
                    {
                        "node_id": "a",
                        "node_type": "x",
                        "input_ports": [{"name": "p", "data_type": "bogus"}],
                    }
                ],
            }
        )


def test_from_dict_rejects_non_list_ports() -> None:
    with pytest.raises(WorkflowError, match="ports must be lists"):
        Workflow.from_dict(
            {
                "schema_version": 1,
                "nodes": [{"node_id": "a", "node_type": "x", "input_ports": "nope"}],
            }
        )


def test_from_dict_rejects_non_mapping_configuration() -> None:
    with pytest.raises(WorkflowError, match="configuration must be a mapping"):
        Workflow.from_dict(
            {
                "schema_version": 1,
                "nodes": [{"node_id": "a", "node_type": "x", "configuration": []}],
            }
        )


def test_from_dict_rejects_non_mapping_root() -> None:
    with pytest.raises(WorkflowError, match="must be a mapping"):
        Workflow.from_dict([])  # type: ignore[arg-type]


def test_deserialize_rejects_unsupported_schema_version() -> None:
    with pytest.raises(WorkflowError, match="Unsupported workflow schema version"):
        JsonWorkflowSerializer().deserialize('{"schema_version": 999}')


def test_deserialize_rejects_invalid_node_definition() -> None:
    with pytest.raises(WorkflowError, match="node_id"):
        JsonWorkflowSerializer().deserialize('{"schema_version": 1, "nodes": [{}]}')


def test_existing_valid_workflow_still_loads() -> None:
    """Backward compatibility: a minimal valid payload loads with defaults."""
    workflow = Workflow.from_dict({"schema_version": 1, "name": "legacy"})

    assert workflow.name == "legacy"
    assert workflow.schema_version == 1
    assert workflow.nodes == []
    assert workflow.edges == []
    assert workflow.workflow_id
