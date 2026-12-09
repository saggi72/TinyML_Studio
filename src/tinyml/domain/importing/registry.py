"""DataReader adapter registry.

The registry is dependency-injected (never a global mutable singleton) and stores adapter
metadata plus optional factories. It never imports or executes code from imported data.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum

from tinyml.core.exceptions import AdapterDependencyError, AdapterNotFoundError
from tinyml.domain.importing.reader import DataReader


class AdapterStatus(StrEnum):
    """Availability status of a registered adapter."""

    AVAILABLE = "AVAILABLE"
    DEPENDENCY_MISSING = "DEPENDENCY_MISSING"
    DISABLED = "DISABLED"
    NOT_IMPLEMENTED = "NOT_IMPLEMENTED"
    NOT_SUPPORTED = "NOT_SUPPORTED"


@dataclass(frozen=True)
class AdapterInfo:
    """Metadata describing a reader adapter."""

    format_id: str
    supported_extensions: tuple[str, ...]
    reader_version: str
    capabilities: frozenset[str] = frozenset()
    dependencies: tuple[str, ...] = ()
    status: AdapterStatus = AdapterStatus.AVAILABLE
    test_only: bool = False


@dataclass
class _Registration:
    info: AdapterInfo
    factory: Callable[[], DataReader] | None = None
    instance: DataReader | None = None


class ReaderAdapterRegistry:
    """Registry of DataReader adapters keyed by ``format_id``."""

    def __init__(self) -> None:
        self._registrations: dict[str, _Registration] = {}

    # -- registration -----------------------------------------------------

    def register(
        self,
        info: AdapterInfo,
        *,
        factory: Callable[[], DataReader] | None = None,
        instance: DataReader | None = None,
    ) -> None:
        """Register an adapter. Duplicate ``format_id`` registrations are rejected."""
        if not info.format_id:
            raise AdapterNotFoundError(
                "Adapter info requires a non-empty format_id",
                code="IMPORT_ADAPTER_INVALID",
            )
        if info.format_id in self._registrations:
            raise AdapterNotFoundError(
                f"Duplicate adapter registration: {info.format_id}",
                code="IMPORT_ADAPTER_DUPLICATE",
                context={"format_id": info.format_id},
            )
        if factory is None and instance is None:
            raise AdapterNotFoundError(
                f"Adapter {info.format_id} requires a factory or an instance",
                code="IMPORT_ADAPTER_INVALID",
            )
        self._registrations[info.format_id] = _Registration(
            info=info, factory=factory, instance=instance
        )

    def unregister(self, format_id: str) -> None:
        self._registrations.pop(format_id, None)

    # -- queries ----------------------------------------------------------

    def get_info(self, format_id: str) -> AdapterInfo:
        try:
            return self._registrations[format_id].info
        except KeyError as exc:
            raise AdapterNotFoundError(
                f"No adapter registered for format: {format_id}",
                code="IMPORT_ADAPTER_NOT_FOUND",
                context={"format_id": format_id},
            ) from exc

    def list_adapters(self) -> list[AdapterInfo]:
        return sorted((r.info for r in self._registrations.values()), key=lambda i: i.format_id)

    def has_adapter(self, format_id: str) -> bool:
        return format_id in self._registrations

    def resolve(self, format_id: str) -> DataReader:
        """Return a reader instance for ``format_id``, checking availability."""
        try:
            registration = self._registrations[format_id]
        except KeyError as exc:
            raise AdapterNotFoundError(
                f"No adapter registered for format: {format_id}",
                code="IMPORT_ADAPTER_NOT_FOUND",
                context={"format_id": format_id},
            ) from exc

        info = registration.info
        if info.status == AdapterStatus.DISABLED:
            raise AdapterNotFoundError(
                f"Adapter is disabled: {format_id}",
                code="IMPORT_ADAPTER_DISABLED",
                context={"format_id": format_id},
            )
        if info.status == AdapterStatus.DEPENDENCY_MISSING:
            raise AdapterDependencyError(
                f"Adapter dependency missing for format: {format_id}",
                code="IMPORT_ADAPTER_DEPENDENCY",
                context={"format_id": format_id, "dependencies": list(info.dependencies)},
            )
        if info.status in (AdapterStatus.NOT_IMPLEMENTED, AdapterStatus.NOT_SUPPORTED):
            raise AdapterNotFoundError(
                f"Adapter is not available ({info.status.value}): {format_id}",
                code="IMPORT_ADAPTER_UNAVAILABLE",
                context={"format_id": format_id, "status": info.status.value},
            )

        if registration.instance is not None:
            return registration.instance
        assert registration.factory is not None
        instance = registration.factory()
        registration.instance = instance
        return instance

    def supports_extension(self, extension: str) -> list[AdapterInfo]:
        """Return available adapters whose extensions include ``extension``."""
        ext = extension.lower()
        if not ext.startswith("."):
            ext = f".{ext}"
        return [
            info
            for info in self.list_adapters()
            if ext in info.supported_extensions and info.status == AdapterStatus.AVAILABLE
        ]

    def __len__(self) -> int:
        return len(self._registrations)
