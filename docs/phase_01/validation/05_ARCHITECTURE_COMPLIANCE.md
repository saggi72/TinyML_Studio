# 05 — ARCHITECTURE COMPLIANCE (Validation Stage 4)

**Date:** 2026-12-08

---

## 1. Layer Dependency Rules

Verified by `tests/architecture/test_layers.py` (AST analysis) and manual inspection.

| Rule | Check | Result |
|---|---|---|
| Domain must not import GUI | `test_domain_does_not_import_pyqt` | **PASS** |
| Domain must not import infrastructure | `test_layer_dependencies` | **PASS** |
| Domain must not import application/adapters | `test_layer_dependencies` | **PASS** |
| Application must not import GUI | `test_layer_dependencies` | **PASS** |
| Infrastructure must not import GUI | `test_layer_dependencies` | **PASS** |
| Adapters must not use QWidget | manual grep | **PASS** (none) |
| GUI must not access infrastructure directly | manual grep | **PASS** (none) |
| Core must not import GUI | `test_layer_dependencies` | **PASS** |
| Core must not import infra/app/adapters (except bootstrap) | `test_core_does_not_import_infrastructure_except_bootstrap` | **PASS** |
| No circular imports | `test_no_circular_imports` (imports all 85 modules) | **PASS** |

### Documented deviation

`core/bootstrap.py` is the **single composition root** and the only core module allowed to
import infrastructure, application and adapter modules. This is intentional, documented in
`docs/phase_01/architecture/PHASE_01_ARCHITECTURE.md`, and enforced by a dedicated test that excludes
only `bootstrap.py`.

## 2. Separation of Concerns

| Concern | Location | Verdict |
|---|---|---|
| Business logic | `application/`, `domain/` | ✔ not in GUI |
| UI logic | `gui/` | ✔ thin, delegates to services |
| Data persistence | `infrastructure/repositories/`, `infrastructure/database/` | ✔ |
| Event communication | `core/events/` | ✔ single bus |
| Task execution | `core/tasks/` | ✔ QThreadPool |
| Configuration | `infrastructure/config/` | ✔ |
| Hardware abstraction | `domain/hardware/` + `adapters/hardware/` | ✔ |
| Deployment contracts | `domain/deployment/` | ✔ |

### Class responsibility review

| Class | Lines | Responsibilities | Verdict |
|---|---:|---|---|
| `MainWindow` | 185 | Menus, docks, pages, event handling | Acceptable for a main window; delegates logic to services |
| `TaskManager` | ~170 | Submit, cancel, track, emit | Cohesive |
| `FileProjectRepository` | ~140 | Create/save/load/delete | Cohesive |
| `ConfigManager` | ~110 | Load/save/validate | Cohesive |
| `EventBus` | ~110 | Pub/sub + history | Cohesive |

No god classes detected. No module imports an excessive number of unrelated modules.

## 3. Extensibility Verification

| Extension point | Mechanism | Verdict |
|---|---|---|
| New algorithm | Plugin category `model`/`training` + engine layer (future) | ✔ interface ready |
| New dataset adapter | Plugin category `dataset` + `DatasetReference` | ✔ |
| New model provider | Plugin category `model` + `ModelReference` | ✔ |
| New hardware profile | Drop YAML/JSON in `profiles/` + registry | ✔ verified by loader |
| New runtime adapter | `RuntimeAdapter` contract + registry | ✔ |
| New compiler adapter | `CompilerAdapter` contract + registry | ✔ |
| New C code generator | `CodeGenerator` contract + `SourceLanguage.C` | ✔ |
| New C++ code generator | `CodeGenerator` contract + `SourceLanguage.CPP` | ✔ |
| New workflow node | `WorkflowNode` with typed ports | ✔ |

All extension points exist as contracts or registries. None require modifying core code.

## 4. Architecture Confirmation

| Element | Status |
|---|---|
| Modular Monolith | ✔ single deployable, layered packages |
| Hexagonal Architecture | ✔ domain contracts + adapters |
| Plugin Architecture | ✔ metadata foundation |
| Event-driven communication | ✔ single EventBus |
| DAG workflow foundation | ✔ validation + cycle detection |
| Adapter-based deployment | ✔ 8 contracts + registry |
| Local-first execution | ✔ no network dependencies |
| Simple DI | ✔ ServiceRegistry (no framework) |

## 5. Findings

| ID | Finding | Severity |
|---|---|---|
| AR-01 | `bootstrap.py` imports across layers (documented composition root) | INFO — accepted |
| AR-02 | `gui/resources/__init__.py` is docstring-only | INFO — package marker |
| AR-03 | Deployment language validation delegated to adapters (none exist) | LOW |

## 6. Conclusion

**Architecture compliance: PASS.** All layer rules hold, no circular imports, no GUI
leakage into domain/infrastructure/adapters, and every planned extension point exists as a
contract or registry.
