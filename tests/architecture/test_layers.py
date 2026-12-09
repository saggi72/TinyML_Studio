"""Architecture tests: layer dependency rules and import hygiene."""

from __future__ import annotations

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "tinyml"

FORBIDDEN_IMPORTS: dict[str, tuple[str, ...]] = {
    # Domain must not depend on GUI, infrastructure, application or adapters.
    "domain": ("tinyml.gui", "tinyml.infrastructure", "tinyml.application", "tinyml.adapters"),
    # Application must not depend on GUI.
    "application": ("tinyml.gui",),
    # Infrastructure must not depend on GUI.
    "infrastructure": ("tinyml.gui",),
    # Plugins must not depend on GUI.
    "plugins": ("tinyml.gui",),
    # Core must not depend on GUI. bootstrap.py is the composition root and may import
    # infrastructure/application/adapters at runtime (documented deviation).
    "core": ("tinyml.gui",),
}

#: Optional ML packages that must never be imported at module load time.
FORBIDDEN_OPTIONAL_PACKAGES: tuple[str, ...] = (
    "tensorflow",
    "tflite_runtime",
    "tflite_micro",
    "onnx",
    "onnxruntime",
    "torch",
)


def _iter_modules(package: str) -> list[Path]:
    return sorted((SRC / package).rglob("*.py"))


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
    return modules


def test_layer_dependencies() -> None:
    violations: list[str] = []
    for package, forbidden in FORBIDDEN_IMPORTS.items():
        for path in _iter_modules(package):
            for module in _imports(path):
                if any(module == f or module.startswith(f + ".") for f in forbidden):
                    violations.append(f"{path.relative_to(SRC)} imports {module}")
    assert not violations, "Layer violations:\n" + "\n".join(violations)


def test_core_does_not_import_infrastructure_except_bootstrap() -> None:
    violations: list[str] = []
    for path in _iter_modules("core"):
        if path.name == "bootstrap.py":
            continue
        for module in _imports(path):
            if module.startswith(
                ("tinyml.infrastructure", "tinyml.application", "tinyml.adapters")
            ):
                violations.append(f"{path.relative_to(SRC)} imports {module}")
    assert not violations, "Core violations:\n" + "\n".join(violations)


def test_domain_does_not_import_pyqt() -> None:
    violations: list[str] = []
    for path in _iter_modules("domain"):
        for module in _imports(path):
            if module.startswith("PyQt6"):
                violations.append(f"{path.relative_to(SRC)} imports {module}")
    assert not violations, "Domain GUI violations:\n" + "\n".join(violations)


def test_no_circular_imports() -> None:
    """Import every module in a fresh interpreter order and ensure none fail."""
    import importlib

    modules: list[str] = []
    for path in SRC.rglob("*.py"):
        relative = path.relative_to(SRC.parent).with_suffix("")
        parts = list(relative.parts)
        if parts[-1] == "__init__":
            parts = parts[:-1]
        modules.append(".".join(parts))

    for module in sorted(modules):
        importlib.import_module(module)


def test_runtime_packages_follow_layer_rules() -> None:
    """ADP-M03 packages: domain must not import adapters/infrastructure/application."""
    violations: list[str] = []
    for path in _iter_modules("domain/runtime"):
        for module in _imports(path):
            if module.startswith(
                ("tinyml.adapters", "tinyml.infrastructure", "tinyml.application", "tinyml.gui")
            ):
                violations.append(f"{path.relative_to(SRC)} imports {module}")
    assert not violations, "Runtime domain violations:\n" + "\n".join(violations)


def _module_level_imports(path: Path) -> set[str]:
    """Return only imports at module level (not inside functions)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    modules: set[str] = set()
    for node in tree.body:  # top-level statements only
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
    return modules


def test_no_optional_ml_package_imported_at_module_load() -> None:
    """No module may import an optional ML package at module level (lazy imports are fine)."""
    violations: list[str] = []
    for path in SRC.rglob("*.py"):
        for module in _module_level_imports(path):
            root = module.split(".")[0]
            if root in FORBIDDEN_OPTIONAL_PACKAGES:
                violations.append(f"{path.relative_to(SRC)} imports {module}")
    assert not violations, "Optional package imports:\n" + "\n".join(violations)


def test_runtime_domain_has_no_pyqt() -> None:
    violations: list[str] = []
    for path in _iter_modules("domain/runtime"):
        for module in _imports(path):
            if module.startswith("PyQt6"):
                violations.append(f"{path.relative_to(SRC)} imports {module}")
    assert not violations, "Runtime GUI violations:\n" + "\n".join(violations)
