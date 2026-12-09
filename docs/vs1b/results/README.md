# VS1-B Results — Evidence Folder

Folder này chứa **kết quả thực đo** của phase VS1-B (bao gồm VS1-A.1 corrections).

## Nội dung

| File | Nội dung | Evidence kind |
|---|---|---|
| `RESULTS_REPORT.md` | Báo cáo tổng hợp | — |
| `pytest_coverage.txt` | Full test run + coverage per module | — |
| `coverage.json` | Machine-readable coverage | — |
| `metrics.json` | Training metrics | — |
| `parity_report.json` / `.md` | Host parity Python vs C | BUILD_VERIFIED (host) |
| `manifest.json` | Artifact hash, spec hash, resource estimate | ESTIMATED |
| `static_report_O2.json` | Section sizes, map attribution, stack (-O2) | STATIC_ANALYSIS |
| `static_report_Os.json` | Section sizes, map attribution, stack (-Os) | STATIC_ANALYSIS |
| `build_log_O2.txt` | Full compiler output (-O2) | — |
| `build_log_Os.txt` | Full compiler output (-Os) | — |
| `compatibility/*.json` | ADP-M03 compatibility reports | — |

## Cách tái tạo

```powershell
$env:PYTHONPATH = "src"
$env:QT_QPA_PLATFORM = "offscreen"

# 1. Chạy pipeline
.venv\Scripts\python.exe -m tinyml.cli vs1 run `
    --spec spec.yaml --out deploy --generate-dataset

# 2. Build firmware
.venv\Scripts\python.exe -m tinyml.cli vs1 firmware build --out deploy --variant O2
.venv\Scripts\python.exe -m tinyml.cli vs1 firmware build --out deploy --variant Os

# 3. Test suite + coverage
.venv\Scripts\python.exe -m pytest -q --cov=tinyml --cov-report=term
```

## Lưu ý

- Dataset là **SYNTHETIC** — accuracy 1.000 không phải hiệu năng thực tế.
- B2 (flash + on-target measurement) là **NOT_VERIFIED** — không có board.
- Không có simulated measurements nào trong folder này.
