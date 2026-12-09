# TinyML Studio — Tổng quan Dự án

**Bối cảnh · Tác dụng · Trạng thái**
**Cập nhật:** 2026-12-09

---

# 1. BỐI CẢNH

## 1.1. Xu hướng thị trường

AI đang dịch chuyển từ cloud xuống thiết bị nhúng:

- **TinyML / Edge AI**: inference chạy trực tiếp trên MCU (STM32, ESP32) và edge computer.
- **Nhu cầu công nghiệp**: predictive maintenance, motion control, anomaly detection,
  computer vision trên dây chuyền sản xuất.
- **Lợi ích**: độ trễ thấp, không phụ thuộc mạng, bảo mật dữ liệu tại chỗ, chi phí vận hành thấp.

MCU hiện đại đã đủ tài nguyên để chạy model nhỏ (vài chục KB RAM, vài trăm KB Flash),
nhưng **quy trình phát triển để đưa model lên đó vẫn rất phân mảnh**.

## 1.2. Vấn đề thực tế

Quy trình phát triển AI cho nhúng hiện nay phải ghép nhiều công cụ rời rạc:

| Bước | Công cụ hiện tại | Vấn đề |
|---|---|---|
| Thu thập & xử lý dữ liệu | Python scripts, pandas, numpy | Không versioned, không reproducible |
| Huấn luyện | Jupyter, PyTorch, TensorFlow | Tách rời khỏi deployment |
| Tối ưu | TFLite converter, ONNX tools | Không biết target thật cần gì |
| Sinh mã C/C++ | Viết tay hoặc tool của vendor | Không kiểm chứng được |
| Triển khai | STM32CubeIDE, ESP-IDF | Toolchain riêng từng hãng |
| Benchmark | Đo thủ công trên board | Không có baseline so sánh |

### Hệ quả cụ thể

1. **Không reproducible**: không track được model version, preprocessing parameters,
   dataset gốc → không tái tạo được kết quả.
2. **Sai lệch preprocessing âm thầm**: model train trên dữ liệu đã chuẩn hóa nhưng
   inference trên MCU nhận dữ liệu thô → kết quả sai mà không báo lỗi.
3. **Thử-sai tốn thời gian**: không biết trước model có chạy được trên target không
   (RAM/Flash/operator support) → phải thử trên phần cứng thật.
4. **Không có bằng chứng xác minh**: không phân biệt được đâu là kết quả đo thật,
   đâu là ước lượng, đâu là chưa kiểm tra.
5. **Khóa cứng vào vendor**: model gắn chặt với runtime của một hãng, khó chuyển đổi.

## 1.3. Khoảng trống

Chưa có công cụ thống nhất cho toàn bộ vòng đời AI nhúng với đầy đủ:

- **Target-aware optimization** — tối ưu dựa trên profile phần cứng thực.
- **Capability-based compatibility** — đánh giá tương thích bằng capability được khai báo,
  không dựa vào tên chip.
- **Reproducibility** — version, checksum, lineage cho mọi artifact.
- **Verification status rõ ràng** — phân biệt VERIFIED / NOT_VERIFIED / ESTIMATED / MEASURED.
- **Runtime-independent deployment** — sinh mã C/C++ không phụ thuộc Python runtime.

---

# 2. TÁC DỤNG CỦA TINYML STUDIO

## 2.1. Định vị

**TinyML Studio** là phần mềm kỹ thuật đa nền tảng (desktop) cho phép thực hiện toàn bộ
quy trình phát triển ứng dụng AI nhúng trong **một môi trường thống nhất**:

```
Dữ liệu → Xử lý tín hiệu → Train ML/DL → Đánh giá → Tối ưu theo target
        → Convert model → Sinh mã C/C++ → Đóng gói → Deploy → Benchmark thật
```

Không chỉ là công cụ train AI — đây là **Engineering Platform** có khả năng phát triển,
kiểm chứng, chuyển đổi và triển khai thuật toán.

## 2.2. Mười khả năng cốt lõi

| # | Khả năng | Mô tả |
|---|---|---|
| 1 | Thu thập & nhập dữ liệu | CSV, Excel, NPY, Parquet, image dataset, sensor data |
| 2 | Làm sạch & xử lý | Filtering, normalization, windowing, augmentation |
| 3 | Phân tích tín hiệu | FFT, RMS, feature extraction |
| 4 | Xây dựng ML/DL | Regression, classification, RF, SVM, MLP, CNN, LSTM, GRU |
| 5 | Huấn luyện & đánh giá | Training monitor, checkpoint, metrics, confusion matrix |
| 6 | Tối ưu theo phần cứng | Quantization, pruning, operator fusion, memory optimization |
| 7 | Chuyển đổi định dạng | ONNX, TFLite/LiteRT, runtime-specific formats |
| 8 | Sinh mã C/C++ | C99/C11, C++17, static allocation, không phụ thuộc Python |
| 9 | Đóng gói & triển khai | MCU, embedded Linux, edge AI, industrial PC |
| 10 | Benchmark trên phần cứng thật | Latency, RAM, Flash, throughput — đo thực tế |

## 2.3. Đối tượng sử dụng

| Đối tượng | Nhu cầu được giải quyết |
|---|---|
| Kỹ sư nhúng | Đưa AI lên MCU mà không cần tự viết inference engine |
| Kỹ sư ML | Deploy model xuống edge với contract rõ ràng |
| Kỹ sư công nghiệp | Predictive maintenance, motion control, anomaly detection |
| Nhà nghiên cứu | Experiment reproducible, so sánh target công bằng |
| Nhà tích hợp hệ thống | Một platform thay cho chuỗi công cụ rời rạc |

## 2.4. Giá trị khác biệt

1. **Hardware-independent algorithm development** — phát triển thuật toán không gắn
   với phần cứng cụ thể; chọn target sau.
2. **Target-aware optimization** — tối ưu dựa trên Target Profile thực (RAM, Flash,
   FPU, operator support), không dựa trên giả định.
3. **Reproducible** — mọi artifact có version, checksum, lineage; tái tạo được từ
   cùng model + profile + configuration + generator version.
4. **Trung thực kỹ thuật** — phân biệt tuyệt đối:
   - `VERIFIED` vs `NOT_VERIFIED` vs `UNKNOWN`
   - `ESTIMATED` vs `MEASURED`
   - `SUPPORTED` vs `NOT_IMPLEMENTED` vs `DEPENDENCY_MISSING`
   - Không báo PASS khi chưa có bằng chứng kiểm thử.
5. **C/C++ source generation** — deployment không phụ thuộc Python runtime.
6. **Plugin extensibility** — thêm board, chip, runtime, compiler, accelerator qua
   profile và adapter, không sửa core.

## 2.5. Nguyên tắc thiết kế

- Không tự tạo thông số phần cứng — giá trị chưa xác minh để `null`/`UNKNOWN`.
- Không hardcode compatibility theo tên chip — mọi đánh giá dựa trên capability.
- Unknown ≠ unsupported; not verified ≠ compatible.
- Không unsafe deserialization, không tự thực thi model import.
- AI inference không mặc định là thành phần điều khiển thời gian thực hoặc an toàn.

---

# 3. TRẠNG THÁI HIỆN TẠI

## 3.1. Các phase đã hoàn thành

| Phase / Milestone | Nội dung | Trạng thái | Tests |
|---|---|---|---|
| **Phase 01** | Core Application Architecture | COMPLETE | 128 |
| **Phase 02 M01** | Dataset Domain Model | COMPLETE | 36 |
| **Phase 02 M02** | Dataset Repository + Migrations | COMPLETE | 24 |
| **Phase 02 M03** | Dataset Storage Manager | COMPLETE | 33 |
| **Phase 02 M04** | Import Engine Foundation | COMPLETE | 78 |
| **Phase 02 M05** | Format readers | **IN_PROGRESS (CSV only)** | 14 |
| **Phase 03** | Windowing + DSP features | **IN_PROGRESS (subset)** | 24 |
| **Phase 04** | Classical ML training | **IN_PROGRESS (subset)** | 16 |
| **Phase 08** | Experiment tracking | **IN_PROGRESS (subset)** | — |
| **ADP-M01** | Target Profile & Capability System | COMPLETE | 74 |
| **ADP-M02** | Model Artifact & Deployment Contract | COMPLETE | 111 |
| **ADP-M03** | Runtime Adapter Framework | COMPLETE (+M03.1) | 129 |
| **ADP-M05** | Resource estimate (Native C) | **IN_PROGRESS (subset)** | — |
| **ADP-M06** | Native C generation | **IN_PROGRESS (subset)** | — |
| **VS1-A** | Host-side training-to-C pipeline | **COMPLETED_WITH_CONDITIONS** | 70 |
| **VS1-B B1** | Firmware build + static analysis | **COMPLETED** | 57 |
| **VS1-B B2** | Flash + on-target measurement | **NOT_VERIFIED** (no board) | — |

**Tổng: 746 tests pass, 1 skipped (POSIX-only), 0 failed. Coverage 89%. Ruff sạch.**
Schema version: **7**.

## 3.2. Năng lực đã có

| Năng lực | Chi tiết |
|---|---|
| **Nền tảng ứng dụng** | Bootstrap, MainWindow PyQt6, navigation 15 trang, project manager, config, logging, event bus, task manager |
| **Quản lý dữ liệu** | Dataset domain 8 entity, SQLite repository, storage versioned, import engine 10 stage với staging + recovery |
| **CSV time-series** | Delimiter detection, BOM, timestamp jitter, size/row limits, streaming read |
| **Windowing + DSP** | Group split (chống leakage), 10 features + 4 FFT bands, Python + C99 parity |
| **Classical ML** | Decision tree, random forest, logistic regression, MLP; JSON export (no pickle) |
| **Native C generation** | Deterministic, compile sạch `-Wall -Wextra -Werror`, host parity 100% |
| **Target Profile** | Hierarchy Architecture→Family→Chip→Board→Target, capability resolver với conflict detection, 2 reference profile (STM32F407, ESP32-S3) |
| **Model Artifact** | Model lifecycle 11 trạng thái, immutable version + lineage, SHA-256, inspector framework, preprocessing/postprocessing contract, deployment contract |
| **Runtime Framework** | RuntimeAdapter port, descriptor có source + verification state, registry DI, installation detection, 9 bước compatibility evaluation với precedence aggregation, 2 reference adapter (TFLite Micro, Native C) |
| **Experiment tracking** | Training runs, params, metrics, artifact links (migration v6) |
| **Firmware build (B1)** | arm-none-eabi-gcc cross-compile, 2 variants (-O2/-Os), reproducible ELF hash, static analysis (size/map/stack), protocol parser, evidence-kind enforcement (migration v7) |
| **Persistence** | SQLite migration v7 (7 bước), 28 bảng, backup trước upgrade |
| **Kiến trúc** | Modular Monolith, Hexagonal, layer rules enforced bằng AST test, không circular import |

## 3.3. Những gì CHƯA có (trung thực)

| Hạng mục | Trạng thái |
|---|---|
| Excel/Parquet/NPY/image readers | NOT_IMPLEMENTED (M05 IN_PROGRESS) |
| Deep learning training | NOT_IMPLEMENTED |
| Model conversion (ONNX/TFLite) | NOT_IMPLEMENTED |
| Quantization execution | NOT_IMPLEMENTED |
| MLP C forward pass | NOT_IMPLEMENTED (JSON path đúng, C path trả 0) |
| Runtime ranking / automatic selection | NOT_IMPLEMENTED (ADP-M04) |
| Firmware build / flash / OTA | **B1 build DONE**; flash + on-target measurement NOT_VERIFIED (VS1-B B2) |
| Hardware benchmark thật | NOT_VERIFIED (VS1-B B2 — no board) |
| GUI cho Data Center, Model Studio, Deployment Studio | NOT_IMPLEMENTED (placeholder) |
| ONNX inspection | DEPENDENCY_MISSING (cần package `onnx`) |
| TFLite Micro operator table | UNKNOWN (chưa có nguồn chính thức kèm version) |
| Hardware verification | NOT_VERIFIED (chưa thử trên phần cứng thật) |

## 3.4. Roadmap còn lại

| Milestone | Nội dung dự kiến |
|---|---|
| **VS1-B** | Firmware build STM32F407 (arm-none-eabi-gcc + CMake), flash, đo latency qua DWT + UART |
| M05 (tiếp) | Excel, Parquet, NPY, image readers |
| ADP-M04 | Automatic Runtime Selection (ranking dựa trên report ADP-M03) |
| ADP-M05+ | Model conversion, quantization, optimization |
| ADP-M06+ | C/C++ code generation đầy đủ, compiler integration, deployment packaging |
| Phase 03+ | Signal processing, classical ML, deep learning training |
| Phase 09–10 | Model optimization, conversion, cross-platform deployment |
| Phase 11–12 | Remote training, plugin SDK, release |

---

# 4. TÓM TẮT MỘT CÂU

**TinyML Studio** giải quyết vấn đề quy trình AI nhúng bị phân mảnh bằng một platform
thống nhất, trung thực về khả năng (không báo hỗ trợ khi chưa có), reproducible
(version + checksum + lineage), và target-aware (tối ưu theo phần cứng thực) —
từ dữ liệu thô đến firmware chạy trên MCU.

---

## Tài liệu liên quan

| Tài liệu | Đường dẫn |
|---|---|
| Product specification v2.0 | `docs/SPECIFICATION.md` |
| Phase 01 | `docs/phase_01/README.md` |
| Phase 02 | `docs/phase_02/README.md` |
| ADP-M01 | `docs/adp_m01/README.md` |
| ADP-M02 | `docs/adp_m02/README.md` |
| ADP-M03 | `docs/adp_m03/README.md` |
| VS1-A | `docs/vs1/README.md` |
| VS1-B | `docs/vs1b/README.md` |
