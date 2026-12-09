"""Model operator manifest."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from tinyml.domain.model_artifact.schemas import DType


@dataclass(frozen=True)
class ModelOperator:
    """One operator in a computational graph.

    Keeps enough detail for later runtime-compatibility analysis (ADP-M03/04).
    """

    operator_id: str
    operator_name: str
    domain: str = "default"
    version: str = "1"
    input_types: tuple[str, ...] = ()
    output_types: tuple[str, ...] = ()
    attributes: dict[str, Any] = field(default_factory=dict)
    tensor_shapes: tuple[tuple[int, ...], ...] = ()
    dtype: DType | None = None
    quantization: dict[str, Any] = field(default_factory=dict)
    source_node_name: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.operator_id, str) or not self.operator_id.strip():
            raise ValueError("ModelOperator requires a non-empty operator_id")
        if not isinstance(self.operator_name, str) or not self.operator_name.strip():
            raise ValueError("ModelOperator requires a non-empty operator_name")

    def to_dict(self) -> dict[str, Any]:
        return {
            "operator_id": self.operator_id,
            "operator_name": self.operator_name,
            "domain": self.domain,
            "version": self.version,
            "input_types": list(self.input_types),
            "output_types": list(self.output_types),
            "attributes": self.attributes,
            "tensor_shapes": [list(s) for s in self.tensor_shapes],
            "dtype": self.dtype.value if self.dtype else None,
            "quantization": self.quantization,
            "source_node_name": self.source_node_name,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ModelOperator:
        dtype = data.get("dtype")
        return cls(
            operator_id=data["operator_id"],
            operator_name=data["operator_name"],
            domain=data.get("domain", "default"),
            version=data.get("version", "1"),
            input_types=tuple(data.get("input_types", [])),
            output_types=tuple(data.get("output_types", [])),
            attributes=data.get("attributes", {}),
            tensor_shapes=tuple(tuple(s) for s in data.get("tensor_shapes", [])),
            dtype=DType(dtype) if dtype else None,
            quantization=data.get("quantization", {}),
            source_node_name=data.get("source_node_name"),
        )


@dataclass
class OperatorManifest:
    """Collection of operators extracted from a model."""

    operators: list[ModelOperator] = field(default_factory=list)

    def add(self, operator: ModelOperator) -> None:
        self.operators.append(operator)

    @property
    def operator_names(self) -> tuple[str, ...]:
        return tuple(sorted({o.operator_name for o in self.operators}))

    def to_list(self) -> list[dict[str, Any]]:
        return [o.to_dict() for o in self.operators]

    @classmethod
    def from_list(cls, data: list[dict[str, Any]] | None) -> OperatorManifest:
        return cls(operators=[ModelOperator.from_dict(o) for o in (data or [])])
