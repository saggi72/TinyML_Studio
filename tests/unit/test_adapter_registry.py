"""Unit tests for the reader adapter registry (M04)."""

from __future__ import annotations

import pytest

from tinyml.core.exceptions import AdapterDependencyError, AdapterNotFoundError
from tinyml.domain.importing.registry import AdapterInfo, AdapterStatus, ReaderAdapterRegistry
from tinyml.infrastructure.importing.test_reader import TEST_FORMAT_ID, TestOnlyReader


def _info(format_id: str = TEST_FORMAT_ID, **overrides) -> AdapterInfo:  # noqa: ANN003
    data = {
        "format_id": format_id,
        "supported_extensions": (".testdata",),
        "reader_version": "0.0.1-test",
        "capabilities": frozenset({"preview", "read"}),
        "test_only": True,
    }
    data.update(overrides)
    return AdapterInfo(**data)


def test_register_and_resolve() -> None:
    registry = ReaderAdapterRegistry()
    registry.register(_info(), factory=TestOnlyReader)

    reader = registry.resolve(TEST_FORMAT_ID)

    assert isinstance(reader, TestOnlyReader)
    assert registry.has_adapter(TEST_FORMAT_ID)


def test_register_instance() -> None:
    registry = ReaderAdapterRegistry()
    instance = TestOnlyReader()
    registry.register(_info(), instance=instance)

    assert registry.resolve(TEST_FORMAT_ID) is instance


def test_duplicate_registration_rejected() -> None:
    registry = ReaderAdapterRegistry()
    registry.register(_info(), factory=TestOnlyReader)

    with pytest.raises(AdapterNotFoundError, match="Duplicate adapter registration"):
        registry.register(_info(), factory=TestOnlyReader)


def test_missing_adapter_raises() -> None:
    registry = ReaderAdapterRegistry()

    with pytest.raises(AdapterNotFoundError, match="No adapter registered"):
        registry.resolve("missing")


def test_registration_requires_factory_or_instance() -> None:
    registry = ReaderAdapterRegistry()

    with pytest.raises(AdapterNotFoundError, match="factory or an instance"):
        registry.register(_info())


def test_registration_requires_format_id() -> None:
    registry = ReaderAdapterRegistry()

    with pytest.raises(AdapterNotFoundError, match="format_id"):
        registry.register(_info(format_id=""), factory=TestOnlyReader)


def test_disabled_adapter_rejected() -> None:
    registry = ReaderAdapterRegistry()
    registry.register(_info(status=AdapterStatus.DISABLED), factory=TestOnlyReader)

    with pytest.raises(AdapterNotFoundError, match="disabled"):
        registry.resolve(TEST_FORMAT_ID)


def test_dependency_missing_adapter_rejected() -> None:
    registry = ReaderAdapterRegistry()
    registry.register(
        _info(status=AdapterStatus.DEPENDENCY_MISSING, dependencies=("pandas",)),
        factory=TestOnlyReader,
    )

    with pytest.raises(AdapterDependencyError, match="dependency missing"):
        registry.resolve(TEST_FORMAT_ID)


def test_not_implemented_adapter_rejected() -> None:
    registry = ReaderAdapterRegistry()
    registry.register(_info(status=AdapterStatus.NOT_IMPLEMENTED), factory=TestOnlyReader)

    with pytest.raises(AdapterNotFoundError, match="not available"):
        registry.resolve(TEST_FORMAT_ID)


def test_unregister() -> None:
    registry = ReaderAdapterRegistry()
    registry.register(_info(), factory=TestOnlyReader)

    registry.unregister(TEST_FORMAT_ID)

    assert not registry.has_adapter(TEST_FORMAT_ID)
    assert len(registry) == 0


def test_list_adapters_sorted() -> None:
    registry = ReaderAdapterRegistry()
    registry.register(_info("b"), factory=TestOnlyReader)
    registry.register(_info("a"), factory=TestOnlyReader)

    assert [i.format_id for i in registry.list_adapters()] == ["a", "b"]


def test_supports_extension() -> None:
    registry = ReaderAdapterRegistry()
    registry.register(_info(), factory=TestOnlyReader)

    assert registry.supports_extension(".testdata")
    assert registry.supports_extension("testdata")
    assert registry.supports_extension(".csv") == []


def test_supports_extension_skips_unavailable() -> None:
    registry = ReaderAdapterRegistry()
    registry.register(_info(status=AdapterStatus.DISABLED), factory=TestOnlyReader)

    assert registry.supports_extension(".testdata") == []


def test_factory_instance_is_cached() -> None:
    registry = ReaderAdapterRegistry()
    registry.register(_info(), factory=TestOnlyReader)

    assert registry.resolve(TEST_FORMAT_ID) is registry.resolve(TEST_FORMAT_ID)
