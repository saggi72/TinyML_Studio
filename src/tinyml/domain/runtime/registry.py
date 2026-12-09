"""Runtime adapter registry (dependency-injected, never a global singleton)."""

from __future__ import annotations

from tinyml.core.exceptions import RuntimeErrorBase
from tinyml.domain.runtime.adapter import RuntimeAdapter
from tinyml.domain.runtime.descriptor import RuntimeDescriptor


class RuntimeAdapterRegistry:
    """Registry of runtime adapters keyed by ``runtime_id``."""

    def __init__(self) -> None:
        self._adapters: dict[str, RuntimeAdapter] = {}

    def register(self, adapter: RuntimeAdapter) -> None:
        descriptor = adapter.descriptor()
        if not descriptor.runtime_id:
            raise RuntimeErrorBase(
                "Runtime adapter requires a non-empty runtime_id",
                code="RUNTIME_ADAPTER_INVALID",
            )
        if descriptor.runtime_id in self._adapters:
            raise RuntimeErrorBase(
                f"Duplicate runtime adapter registration: {descriptor.runtime_id}",
                code="RUNTIME_ADAPTER_DUPLICATE",
                context={"runtime_id": descriptor.runtime_id},
            )
        self._adapters[descriptor.runtime_id] = adapter

    def unregister(self, runtime_id: str) -> None:
        self._adapters.pop(runtime_id, None)

    def get(self, runtime_id: str) -> RuntimeAdapter:
        try:
            return self._adapters[runtime_id]
        except KeyError as exc:
            raise RuntimeErrorBase(
                f"Unknown runtime adapter: {runtime_id}",
                code="RUNTIME_ADAPTER_NOT_FOUND",
                context={"runtime_id": runtime_id},
            ) from exc

    def has(self, runtime_id: str) -> bool:
        return runtime_id in self._adapters

    def list_descriptors(self) -> list[RuntimeDescriptor]:
        return sorted(
            (a.descriptor() for a in self._adapters.values()), key=lambda d: d.runtime_id
        )

    def list_adapters(self) -> list[RuntimeAdapter]:
        return sorted(self._adapters.values(), key=lambda a: a.descriptor().runtime_id)

    def __len__(self) -> int:
        return len(self._adapters)
