# PHASE 01 ARCHITECTURE — Core Application Architecture

**Version:** 1.0
**Date:** 2026-12-08
**Status:** Implemented and tested

---

## 1. Architectural Style

- **Modular Monolith** with strict layer boundaries.
- **Hexagonal Architecture**: domain contracts at the center, adapters at the edge.
- **Event-driven communication** between modules through a single `EventBus`.
- **Plugin Architecture**: metadata-only plugin foundation in Phase 01.
- **DAG-based workflow foundation** (validation only; execution engine in a later phase).
- **Simple dependency injection** via a type-keyed `ServiceRegistry` (no DI framework).

## 2. Layer Model

```
┌─────────────────────────────────────────────────────────────┐
│ Presentation (gui/)                                         │
│   MainWindow, NavigationPanel, Pages, Dialogs, Widgets      │
│   EventBridge: event bus -> Qt signals (GUI thread)         │
├─────────────────────────────────────────────────────────────┤
│ Application (application/)                                  │
│   ProjectManager, WorkflowService, HardwareService,         │
│   DeploymentService                                         │
├─────────────────────────────────────────────────────────────┤
│ Domain (domain/)                                            │
│   Project, Workflow graph, HardwareProfile, Deployment      │
│   contracts, Dataset/Model references, repository contracts │
├─────────────────────────────────────────────────────────────┤
│ Infrastructure (infrastructure/)                            │
│   Database (SQLite/SQLAlchemy), ConfigManager,              │
│   FileProjectRepository, atomic file storage, AppPaths      │
├─────────────────────────────────────────────────────────────┤
│ Adapters (adapters/)                                        │
│   HardwareProfileLoader, JsonWorkflowSerializer,            │
│   PluginManifestLoader                                      │
├─────────────────────────────────────────────────────────────┤
│ Core (core/)                                                │
│   bootstrap (composition root), ApplicationContext,         │
│   ServiceRegistry, EventBus, TaskManager, logging,          │
│   exceptions, Result                                         │
└─────────────────────────────────────────────────────────────┘
```

### Dependency rules (enforced by `tests/architecture/test_layers.py`)

| Layer | May import | Must NOT import |
|---|---|---|
| `domain` | `core` | `gui`, `infrastructure`, `application`, `adapters`, PyQt6 |
| `application` | `core`, `domain`, `infrastructure` (storage helpers) | `gui` |
| `infrastructure` | `core`, `domain` | `gui` |
| `adapters` | `core`, `domain` | `gui` |
| `plugins` | `core` | `gui` |
| `core` | `core` only | `gui`; infrastructure/application/adapters **except** `bootstrap.py` |

`core/bootstrap.py` is the **single composition root** and the only core module allowed to
import infrastructure, application and adapter modules at runtime. This is a documented,
test-enforced deviation.

## 3. Startup Sequence

`tinyml.main.main()` → `QApplication` → `bootstrap()`:

1. Resolve `AppPaths` (platform user-data directory) and create directories.
2. Initialize logging (console + rotating file in `<data>/logs/`).
3. Load and validate configuration (`<data>/config/config.yaml` or `config.json`; defaults when absent).
4. Re-initialize logging with configured level/rotation.
5. Initialize SQLite database (`<data>/tinyml_studio.db`), create schema, record schema version.
6. Create `ApplicationContext` (event bus + service registry).
7. Attach `EventBusLogHandler` so log records become `log.message` events for the GUI.
8. Register services: ConfigManager, AppConfig, AppPaths, Database, TaskManager,
   FileProjectRepository, ProjectManager, WorkflowService, HardwareProfileRegistry,
   HardwareService, DeploymentAdapterRegistry, DeploymentService, PluginRegistry,
   PluginManifestLoader.
9. Register shutdown callbacks (LIFO): remove log handler, wait for tasks, dispose database.
10. Emit `application.started`.

Shutdown: `shutdown(context)` emits `application.shutdown`, then runs callbacks in reverse order.

## 4. Event Flow

```
Producer (any thread) ──publish──> EventBus ──sync call──> Subscribers
                                      │
                                      └──> EventBridge (GUI) ──Qt signal──> MainWindow slots
                                                                           (GUI thread)
```

- Domain events are synchronous on the publishing thread.
- Background task events originate on worker threads; the `EventBridge` re-emits them as a
  Qt signal so widget updates always happen on the GUI thread.
- A failing subscriber is logged and isolated; it never stops other subscribers.
- Event history is bounded (200 events) for diagnostics.

## 5. Task Lifecycle

```
CREATED -> QUEUED -> RUNNING -> COMPLETED
                            -> FAILED
                            -> CANCEL_REQUESTED -> CANCELLED
         QUEUED -> CANCELLED (cancelled before start)
```

- Execution: `QThreadPool` (max threads from config).
- Cancellation is **cooperative**: task bodies call `context.check_cancelled()`.
  The manager never claims to force-stop native work.
- Progress: `context.report_progress(0..1, message)` → `task.progress` event + Qt signal.
- Task bodies never touch widgets.

## 6. Project Storage

```
<project>/
    project.json          # metadata, written atomically
    config/
    datasets/
    workflows/
    models/
    experiments/
    deployments/
    artifacts/
    logs/
```

`project.json` fields: `project_id`, `project_name`, `description`, `created_at`,
`updated_at`, `schema_version`, `application_version`, `metadata`.

Load validation: JSON syntax → required fields → schema version → value parsing.
Unsupported schema versions are rejected with `PROJECT_SCHEMA_UNSUPPORTED` (migration hook
for later phases).

## 7. Workflow Schema

```json
{
  "workflow_id": "...",
  "name": "...",
  "description": "...",
  "schema_version": 1,
  "nodes": [
    {
      "node_id": "a",
      "node_type": "input",
      "node_version": "1.0.0",
      "label": "",
      "input_ports": [{"name": "in", "data_type": "dataset", "required": true}],
      "output_ports": [{"name": "out", "data_type": "dataset", "required": true}],
      "configuration": {}
    }
  ],
  "edges": [
    {"source_node": "a", "source_port": "out", "target_node": "b", "target_port": "in"}
  ]
}
```

Validation: duplicate node IDs, duplicate edges, missing endpoints, missing ports,
port type mismatch (`any` is compatible with everything), cycle detection (NetworkX).

## 8. Target Profile Schema

```yaml
target_id: stm32f407-discovery-sample
manufacturer: STMicroelectronics
board_name: STM32F407 Discovery (SAMPLE)
chip_name: STM32F407VG
category: mcu            # mcu | embedded_linux | edge_ai | industrial_pc
architecture: ARM Cortex-M4
cpu: null                # null when not verified
ram_bytes: null
flash_bytes: null
compiler: null
runtime: null
supported_formats: []
supported_operators: []
supported_data_types: []
capabilities: []
schema_version: 1
verification_status: NOT_VERIFIED   # VERIFIED | NOT_VERIFIED | UNKNOWN
source_information:
  source: sample
  reference: "..."
```

Unverified values stay `null`; profiles never invent hardware specifications.

## 9. Deployment Contracts

Base: `DeploymentAdapter` with `capabilities()`, `supports(request)`, `execute(request)`.

Specializations: `ModelExporter`, `ModelConverter`, `RuntimeAdapter`, `CompilerAdapter`,
`CodeGenerator`, `HardwareAdapter`, `DeploymentPackager`, `BenchmarkAdapter`.

- Modes: `MODEL_EXPORT`, `NATIVE_SOURCE`.
- Languages: `C`, `CPP`.
- Compatibility statuses: `SUPPORTED`, `PARTIALLY_SUPPORTED`, `NOT_SUPPORTED`,
  `NOT_VERIFIED`, `NOT_IMPLEMENTED`.
- With no adapters registered (Phase 01), every request resolves to `NOT_IMPLEMENTED`.

## 10. Error Handling

```
TinyMLException
├── ApplicationError
├── ConfigurationError
├── ProjectError
├── DatabaseError
├── PluginError
├── WorkflowError
├── HardwareProfileError
├── DeploymentError
└── TaskError
```

Each exception carries a machine-readable `code` and optional `context`. GUI shows the
message; the log keeps the full traceback. No silent exception swallowing.

## 11. Threading Model

| Work | Thread |
|---|---|
| Widget updates | GUI thread only |
| Task bodies | `QThreadPool` workers |
| Event delivery to GUI | `EventBridge` Qt signal (queued) |
| CPU-intensive workloads | Process worker abstraction — **later phase** |

## 12. Known Phase 01 Limitations

- No workflow execution engine (validation only).
- No plugin code execution (metadata only).
- No deployment adapters (contracts only).
- No ML/DL engines, conversion, code generation or hardware communication.
- GUI pages other than Home and Projects are explicit `NOT_IMPLEMENTED` placeholders.
