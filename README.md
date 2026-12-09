# TinyML Studio

Cross-Platform AI Engineering & Embedded Deployment Platform.

## Requirements

- Python 3.12
- Windows / Linux / macOS (desktop)

## Setup

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

## Run

```powershell
.venv\Scripts\python.exe main.py
```

## Test

```powershell
.venv\Scripts\python.exe -m pytest
```

## Lint

```powershell
.venv\Scripts\python.exe -m ruff check src tests
```

## Documentation

Tài liệu được tổ chức theo từng phase/milestone trong `docs/`:

| Thư mục | Nội dung |
|---|---|
| `docs/SPECIFICATION.md` | Product specification v2.0 |
| `docs/PROJECT_OVERVIEW.md` | Tổng quan dự án: bối cảnh, tác dụng, trạng thái |
| `docs/phase_01/` | Phase 01 — Core Application Architecture (audit, completion report, validation package) |
| `docs/phase_02/` | Phase 02 — Data Management & Import Engine (M01–M04) |
| `docs/adp_m01/` | ADP-M01 — Target Profile & Capability System |
| `docs/adp_m02/` | ADP-M02 — Model Artifact & Deployment Contract |

Mỗi thư mục có `README.md` liệt kê toàn bộ tài liệu bên trong.

## Status

| Phase | Trạng thái |
|---|---|
| Phase 01 — Core Application Architecture | COMPLETE (conditions resolved) |
| Phase 02 — Data Management (M01–M04) | COMPLETE (no production format readers yet) |
| ADP-M01 — Target Profile & Capability | COMPLETE (READY WITH CONDITIONS) |
| ADP-M02 — Model Artifact & Deployment Contract | COMPLETE (READY WITH CONDITIONS) |

ML/DL training engines, model conversion, code generation and hardware deployment are
**not implemented** and are explicitly reported as `NOT_IMPLEMENTED`.
