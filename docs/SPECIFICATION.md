# TINYML STUDIO
## SOFTWARE SPECIFICATION & SOFTWARE ARCHITECTURE
### Version 2.0 – Cross-Platform AI Engineering Platform

---

# 1. PRODUCT VISION

## 1.1. Product Definition

TinyML Studio là phần mềm kỹ thuật đa nền tảng, cho phép người dùng thực hiện toàn bộ quy trình phát triển ứng dụng AI:

1. Thu thập và nhập dữ liệu.
2. Làm sạch và xử lý dữ liệu.
3. Phân tích tín hiệu và trích xuất đặc trưng.
4. Xây dựng thuật toán ML/DL.
5. Huấn luyện và đánh giá mô hình.
6. Tối ưu mô hình theo tài nguyên phần cứng.
7. Chuyển đổi mô hình sang các định dạng tương thích.
8. Sinh mã nguồn C/C++.
9. Đóng gói và triển khai lên MCU, Embedded Computer, Edge AI và Industrial PC.
10. Benchmark và xác minh kết quả trên phần cứng thực tế.

Sản phẩm không chỉ là một công cụ train AI. Nó phải là một Engineering Platform có khả năng phát triển, kiểm chứng, chuyển đổi và triển khai thuật toán.

## 1.2. Core Design Principles

- Hardware-independent algorithm development.
- Target-aware model optimization.
- Reproducible training and deployment.
- Visual and programmatic workflow.
- Modular architecture.
- Plugin extensibility.
- C/C++ source generation.
- Runtime-independent deployment architecture.
- Measured hardware performance.
- Explicit compatibility and verification status.

## 1.3. Supported Engineering Domains

- Motion Control.
- Industrial Automation.
- Predictive Maintenance.
- Signal Processing.
- Computer Vision.
- Robotics.
- Industrial IoT.
- Sensor Fusion.
- Embedded AI.
- General Machine Learning.

---

# 2. SYSTEM ARCHITECTURE OVERVIEW

## 2.1. Architecture Model

Sử dụng:

- Modular Monolith.
- Hexagonal Architecture.
- Plugin Architecture.
- Event-driven Communication.
- DAG-based Workflow Engine.
- Adapter-based Hardware Deployment.
- Local-first execution with optional Remote Training.

Không triển khai Microservices trong giai đoạn đầu.

## 2.2. High-level Architecture

Presentation Layer:
- Engineering IDE.
- Visual Workflow Designer.
- Python Console/API.
- Data Visualization.
- Hardware Configuration.
- Deployment Dashboard.

Application Layer:
- Project Manager.
- Workflow Manager.
- Job Orchestrator.
- Experiment Manager.
- Model Registry.
- Deployment Manager.

Domain Layer:
- Project.
- Dataset.
- Processing Pipeline.
- Model.
- Training Run.
- Experiment.
- Hardware Target.
- Deployment Package.
- Benchmark Result.

Engine Layer:
- Data Processing Engine.
- Signal Processing Engine.
- Classical ML Engine.
- Deep Learning Engine.
- Computer Vision Engine.
- AutoML Engine.
- Evaluation Engine.
- Optimization Engine.
- Conversion Engine.
- Code Generation Engine.
- Workflow Execution Engine.

Infrastructure Layer:
- SQLite.
- File Storage.
- Artifact Storage.
- Logging.
- Process Management.
- Python Environment Management.
- Remote Execution.
- Compiler Integration.

Adapter Layer:
- Dataset Adapters.
- Model Framework Adapters.
- Runtime Adapters.
- Compiler Adapters.
- Hardware Adapters.
- Deployment Adapters.
- Communication Adapters.

---

# 3. CROSS-PLATFORM DEPLOYMENT ARCHITECTURE

Đây là kiến trúc trọng tâm được bổ sung trong phiên bản 2.0.

## 3.1. Supported Hardware Categories

### Category A – Microcontrollers

Phần cứng mục tiêu:

- STM32F1/F4/F7/H7/G4.
- STM32U5 và các dòng Cortex-M tương thích.
- ESP32.
- ESP32-S3.
- Các MCU ARM Cortex-M khác.
- Các MCU có accelerator AI thông qua adapter riêng.

Deployment options:

- C source generation.
- C++ source generation.
- TensorFlow Lite Micro.
- CMSIS-NN.
- ESP-DL.
- Runtime hoặc inference library tương thích khác.

Lưu ý: Không giả định mọi MCU đều hỗ trợ tất cả runtime.

### Category B – Embedded Computers

Phần cứng mục tiêu:

- Raspberry Pi.
- NVIDIA Jetson.
- Linux ARM SBC.
- Linux x86 Embedded Computer.
- Industrial Edge Computer.

Deployment options:

- ONNX Runtime.
- LiteRT.
- TensorRT.
- OpenVINO.
- Native C/C++ inference.
- Python inference.

### Category C – Desktop and Industrial PC

Phần cứng mục tiêu:

- Windows x64.
- Linux x64.
- CPU-only PC.
- NVIDIA GPU.
- Intel GPU.
- Các accelerator được runtime hỗ trợ.

Deployment options:

- ONNX Runtime.
- OpenVINO.
- TensorRT.
- PyTorch Runtime.
- Native C/C++.
- Python API.

### Category D – Future Accelerators

Thiết kế kiến trúc để có thể mở rộng:

- NPU.
- DSP.
- FPGA-based inference.
- Vendor-specific AI accelerator.

Không hardcode các loại accelerator này vào Core Engine.

## 3.2. Target Profile System

Mỗi phần cứng phải được định nghĩa bằng một Target Profile độc lập.

Ví dụ:

STM32F407:
- Architecture: ARM Cortex-M4.
- FPU: Hardware floating-point capability.
- RAM: Profile-specific capacity.
- Flash: Profile-specific capacity.
- Compiler: ARM GCC hoặc toolchain tương thích.
- Runtime: Compatible inference backend.
- Supported operations: Runtime-specific.
- Memory alignment: Target-specific.
- Optimization flags: Compiler-specific.

ESP32-S3:
- Architecture: Xtensa LX7.
- RAM: Target-specific.
- Flash: Target-specific.
- Optional PSRAM: Yes/No.
- Compiler: ESP-IDF toolchain.
- Runtime: Compatible ESP-DL hoặc TFLite Micro integration.
- Hardware acceleration: Profile-specific.

Raspberry Pi:
- Architecture: ARM64.
- OS: Linux.
- RAM: Configurable.
- Runtime: ONNX Runtime/LiteRT.
- Compiler: GCC/Clang.
- Optional accelerator: Plugin-based.

Target Profile không được chứa thông số giả định hoặc giá trị mặc định được trình bày như thông số phần cứng thực tế.

Mọi thông số phải có:
- Source.
- Value.
- Unit.
- Confidence.
- Verification status.

## 3.3. Target Profile Schema

Mỗi profile cần chứa:

- target_id.
- manufacturer.
- board_name.
- chip_name.
- architecture.
- instruction_set.
- cpu_frequency.
- ram_capacity.
- flash_capacity.
- external_memory.
- floating_point_support.
- accelerator_information.
- supported_data_types.
- supported_operators.
- compiler.
- compiler_version.
- toolchain_path.
- runtime_options.
- runtime_version.
- supported_model_formats.
- supported_quantization.
- supported_optimizations.
- deployment_method.
- benchmark_interface.
- communication_interface.

Hardware profile phải hỗ trợ inheritance:

Base Architecture Profile
    -> MCU Profile
        -> Chip Profile
            -> Board Profile

Ví dụ:

ARM Cortex-M
    -> STM32 Cortex-M4
        -> STM32F407
            -> STM32F407 Discovery

Điều này giúp tránh tạo profile trùng lặp.

---

# 4. CROSS-PLATFORM MODEL DEPLOYMENT

## 4.1. Two Deployment Modes

TinyML Studio phải hỗ trợ song song hai phương thức triển khai.

### Mode A – Model Export Deployment

Mục tiêu: Chuyển đổi mô hình sang định dạng mà runtime trên thiết bị có thể thực thi.

Pipeline:

Training Framework
    -> Model Exporter
    -> Intermediate Representation
    -> Model Converter
    -> Target Runtime Adapter
    -> Deployment Package

Các định dạng dự kiến:

- ONNX.
- TFLite/LiteRT.
- Runtime-specific model formats.
- Các định dạng native khác thông qua plugin.

Ví dụ:

PyTorch Model
    -> ONNX
    -> ONNX Runtime
    -> Raspberry Pi

PyTorch Model
    -> Supported Conversion Path
    -> TFLite Micro
    -> STM32

Không giả định mọi PyTorch model đều chuyển trực tiếp được sang mọi runtime. Conversion Adapter phải xác minh graph, operator và tensor compatibility.

### Mode B – Native C/C++ Source Generation

Mục tiêu: Sinh mã nguồn có thể tích hợp vào firmware hoặc ứng dụng native.

Pipeline:

Trained Model
    -> Model Graph
    -> Operator Analysis
    -> Code Generator
    -> C/C++ Source
    -> Compiler
    -> Executable/Library
    -> Target Integration

Yêu cầu:

- Generate C source.
- Generate C++ source.
- Generate header files.
- Generate model weights.
- Generate inference interface.
- Generate preprocessing code.
- Generate configuration files.
- Generate build configuration.
- Generate integration documentation.

Không được quảng cáo là mọi thuật toán đều có thể sinh C/C++ tối ưu tự động.

Với những thuật toán chưa có code generator, hệ thống phải:
- Báo NOT_SUPPORTED.
- Cung cấp extension interface.
- Không tạo mã giả rồi báo thành công.

## 4.2. C and C++ Backend

### C Backend

Ưu tiên:
- MCU.
- Bare-metal firmware.
- RTOS.
- Embedded systems.
- Memory-constrained applications.

Yêu cầu:
- C99 hoặc C11 theo cấu hình.
- Không phụ thuộc Python runtime.
- Static memory allocation khi target yêu cầu.
- Không sử dụng dynamic allocation ngoài chính sách target.
- Có thể cấu hình float32/int8.
- Có API khởi tạo, inference, reset và release nếu runtime cần.

### C++ Backend

Ưu tiên:
- Embedded Linux.
- Edge Computer.
- Industrial PC.
- Các model hoặc operator cần abstraction C++.

Yêu cầu:
- C++17 mặc định, có thể cấu hình theo target.
- Không phụ thuộc Python runtime trong bản deployment.
- Tùy chọn exception và RTTI.
- Kiểm soát heap allocation.
- Hỗ trợ static library hoặc source integration.
- Có thể cung cấp wrapper C API.

### Shared Inference Contract

Mọi backend cần tuân thủ một contract logic:

- initialize(configuration).
- load_model(model_data).
- validate_input(input).
- infer(input, output).
- get_status().
- reset().
- release().

C/C++ API thực tế phải được thiết kế phù hợp với runtime và môi trường nhúng, không bắt buộc tất cả backend có cùng implementation.

---

# 5. MODEL OPTIMIZATION ENGINE

## 5.1. Optimization Capabilities

- FP32.
- FP16.
- INT8.
- Dynamic Quantization khi runtime hỗ trợ.
- Static Quantization khi runtime hỗ trợ.
- Quantization-aware Training.
- Pruning.
- Operator Fusion.
- Graph Optimization.
- Constant Folding.
- Memory Optimization.

## 5.2. Target-aware Optimization

Optimization Engine phải nhận:

- Target Profile.
- Original Model.
- Validation Dataset.
- Runtime Compatibility.
- Memory Budget.
- Accuracy Requirement.
- Latency Requirement.
- Flash Budget.
- Power Constraints nếu có dữ liệu đo.

Kết quả:

- Optimized Model.
- Accuracy Comparison.
- Memory Estimation.
- Latency Estimation.
- Supported Operator Report.
- Conversion Report.

Không tự động chọn model chỉ dựa vào accuracy.

## 5.3. Optimization Objective

Hệ thống phải cho phép người dùng cấu hình mục tiêu:

- Maximize accuracy.
- Minimize latency.
- Minimize RAM.
- Minimize Flash.
- Minimize model size.
- Balance accuracy, latency and memory.

Có thể triển khai multi-objective optimization ở các phase nâng cao.

---

# 6. HARDWARE RESOURCE PROFILER

## 6.1. Static Estimation

Đánh giá trước khi triển khai:

- Model size.
- Parameter count.
- Activation memory.
- Tensor arena requirements.
- RAM estimation.
- Flash estimation.
- Operator count.
- Computational complexity.
- Quantization compatibility.

## 6.2. Runtime Benchmark

Đo trên phần cứng thực:

- Initialization time.
- Inference latency.
- Average latency.
- Maximum observed latency.
- Throughput.
- RAM usage.
- Flash usage.
- CPU utilization.
- Power consumption nếu có thiết bị đo tương thích.

Phân biệt rõ:

ESTIMATED:
Kết quả ước lượng từ model, compiler hoặc static analysis.

MEASURED:
Kết quả thực tế thu thập từ phần cứng.

Không được gộp hai loại thành một con số.

---

# 7. WORKFLOW ENGINE

## 7.1. Visual Workflow

Hỗ trợ kéo thả node:

Input:
- CSV.
- Excel.
- CAN.
- Serial.
- Camera.
- Image Dataset.
- Sensor Data.

Processing:
- Filter.
- FFT.
- RMS.
- Normalization.
- Windowing.
- Feature Extraction.
- Data Augmentation.

AI:
- Regression.
- Classification.
- Random Forest.
- SVM.
- MLP.
- CNN.
- LSTM.
- GRU.

Training:
- Train.
- Validation.
- Hyperparameter Optimization.
- Checkpoint.

Evaluation:
- Accuracy.
- Precision.
- Recall.
- F1.
- Confusion Matrix.
- Regression Metrics.

Deployment:
- Target Selection.
- Model Optimization.
- Export.
- C/C++ Generation.
- Build.
- Hardware Benchmark.

## 7.2. Workflow Graph Schema

Mỗi node phải có:

- node_id.
- node_type.
- node_version.
- input_ports.
- output_ports.
- configuration.
- execution_policy.
- resource_requirements.
- cache_policy.
- error_policy.

Mỗi edge phải có:

- source_node.
- source_port.
- target_node.
- target_port.
- data_contract.

## 7.3. Workflow Engine Requirements

- DAG validation.
- Cycle detection.
- Port type validation.
- Dependency validation.
- Data shape validation.
- Deterministic execution order.
- Task cancellation.
- Progress reporting.
- Error recovery.
- Artifact persistence.
- Execution caching.
- Workflow versioning.

Node editor không được chứa thuật toán thực tế. Nó chỉ cấu hình và gọi các engine tương ứng.

---

# 8. ENGINEERING IDE

## 8.1. Main Workspace

Các màn hình:

1. Home.
2. Project Explorer.
3. Data Center.
4. Processing Studio.
5. Model Studio.
6. Training Center.
7. AutoML.
8. Evaluation.
9. Optimization.
10. Workflow Designer.
11. Deployment Studio.
12. Hardware Manager.
13. Benchmark Center.
14. Experiment Manager.
15. Plugin Manager.
16. Settings.

## 8.2. Deployment Studio

Các chức năng:

- Chọn model.
- Chọn target.
- Chọn runtime.
- Chọn C/C++ hoặc Model Export.
- Chọn quantization.
- Kiểm tra operator compatibility.
- Kiểm tra memory budget.
- Generate package.
- Compile nếu toolchain hỗ trợ.
- Deploy nếu adapter hỗ trợ.
- Benchmark.
- Compare results.

## 8.3. Target Compatibility Dashboard

Hiển thị:

- Supported.
- Partially Supported.
- Not Supported.
- Not Verified.

Không sử dụng một trạng thái PASS chung cho tất cả bước.

---

# 9. SOFTWARE TECHNOLOGY STACK

## 9.1. Application

- Python 3.12.
- PyQt6.
- Qt Designer.
- SQLAlchemy.
- SQLite.
- Pydantic.
- PyYAML.

## 9.2. Data Processing

- NumPy.
- SciPy.
- Pandas hoặc Polars.
- OpenCV.
- PyQtGraph.
- Matplotlib.

## 9.3. Machine Learning

- Scikit-learn.
- XGBoost.
- PyTorch.
- Torchvision.
- Optuna.

## 9.4. Model Conversion

- ONNX.
- ONNX Runtime.
- LiteRT/TFLite.
- TensorFlow Lite Micro.
- CMSIS-NN.
- ESP-DL.
- OpenVINO.
- TensorRT.

Chỉ cài các runtime cần thiết cho từng deployment backend. Không bắt buộc cài toàn bộ framework trong môi trường Python chính.

## 9.5. Code Generation

- Jinja2.
- Python AST khi cần.
- C99/C11.
- C++17.
- CMake.
- GCC.
- ARM GCC.
- ESP-IDF toolchain.
- Vendor-specific toolchain adapters.

## 9.6. GUI and Workflow

- PyQt6.
- QGraphicsScene.
- QGraphicsView.
- NetworkX cho graph analysis.
- Custom DAG execution engine.

## 9.7. Testing and Release

- Pytest.
- Coverage.
- Static Analysis.
- Ruff.
- MyPy.
- C/C++ compiler tests.
- Hardware-in-the-loop tests.
- PyInstaller.

---

# 10. PROJECT STRUCTURE

Recommended structure:

tinyml_studio/
│
├── src/
│   └── tinyml/
│       ├── core/
│       │   ├── events/
│       │   ├── logging/
│       │   ├── config/
│       │   ├── task_manager/
│       │   └── plugin_manager/
│       │
│       ├── domain/
│       │   ├── project/
│       │   ├── dataset/
│       │   ├── model/
│       │   ├── workflow/
│       │   ├── training/
│       │   ├── experiment/
│       │   ├── hardware/
│       │   └── deployment/
│       │
│       ├── application/
│       │   ├── project/
│       │   ├── data/
│       │   ├── workflow/
│       │   ├── training/
│       │   ├── optimization/
│       │   └── deployment/
│       │
│       ├── engines/
│       │   ├── processing/
│       │   ├── signal/
│       │   ├── classical_ml/
│       │   ├── deep_learning/
│       │   ├── computer_vision/
│       │   ├── automl/
│       │   ├── evaluation/
│       │   ├── optimization/
│       │   ├── conversion/
│       │   ├── code_generation/
│       │   ├── workflow/
│       │   └── profiling/
│       │
│       ├── deployment/
│       │   ├── profiles/
│       │   ├── exporters/
│       │   ├── converters/
│       │   ├── runtimes/
│       │   ├── compilers/
│       │   ├── generators/
│       │   ├── packagers/
│       │   ├── benchmark/
│       │   └── validators/
│       │
│       ├── adapters/
│       │   ├── datasets/
│       │   ├── frameworks/
│       │   ├── hardware/
│       │   ├── runtimes/
│       │   ├── compilers/
│       │   └── communication/
│       │
│       ├── domains/
│       │   ├── motion/
│       │   ├── predictive_maintenance/
│       │   ├── vision/
│       │   ├── robotics/
│       │   └── industrial_iot/
│       │
│       └── gui/
│           ├── main_window/
│           ├── pages/
│           ├── widgets/
│           ├── workflow_editor/
│           ├── deployment_studio/
│           ├── hardware_manager/
│           └── visualization/
│
├── plugins/
├── profiles/
│   ├── mcu/
│   ├── embedded_linux/
│   ├── edge_ai/
│   └── industrial_pc/
│
├── templates/
│   ├── c/
│   ├── cpp/
│   ├── cmake/
│   └── deployment/
│
├── projects/
├── datasets/
├── model_registry/
├── experiments/
├── artifacts/
├── logs/
├── tests/
├── docs/
├── tools/
├── requirements/
└── pyproject.toml

Runtime data phải được tách khỏi source code.

Không lưu dataset, model checkpoint, firmware build hoặc deployment artifacts trong package source mặc định.

---

# 11. DEPLOYMENT PACKAGE SPECIFICATION

Mỗi deployment package phải có:

- package manifest.
- model artifact.
- model metadata.
- target profile snapshot.
- runtime configuration.
- preprocessing implementation.
- C/C++ source nếu được yêu cầu.
- generated headers.
- model weights.
- compiler configuration.
- build scripts.
- integration guide.
- compatibility report.
- validation report.
- benchmark report nếu đã đo.

Manifest cần ghi:

- package_id.
- package_version.
- model_id.
- model_version.
- source_framework.
- model_format.
- target_id.
- runtime.
- compiler.
- source_language.
- quantization.
- input_schema.
- output_schema.
- preprocessing_version.
- generation_timestamp.
- compatibility_status.
- verification_status.

Package phải tái tạo được từ cùng model, profile, configuration và generator version.

---

# 12. VALIDATION AND VERIFICATION

## 12.1. Validation Levels

Level 1 – Model Validation:
- Model loads.
- Input/output shape valid.
- Reference inference succeeds.

Level 2 – Conversion Validation:
- Conversion succeeds.
- Operator compatibility verified.
- Output numerical comparison succeeds.

Level 3 – Code Generation Validation:
- Source generated.
- Header/source consistency.
- Build configuration valid.
- No unresolved template variables.

Level 4 – Compilation Validation:
- Compiler found.
- Compilation succeeds.
- Linking succeeds where applicable.

Level 5 – Runtime Validation:
- Target runtime initializes.
- Model loads.
- Inference executes.
- Output is valid.

Level 6 – Hardware Validation:
- RAM measured.
- Flash measured.
- Latency measured.
- Throughput measured where applicable.
- Numerical consistency checked.

## 12.2. Status Model

- NOT_STARTED.
- IN_PROGRESS.
- IMPLEMENTED.
- TESTING.
- PASSED.
- FAILED.
- BLOCKED.
- NOT_SUPPORTED.
- NOT_VERIFIED.
- WAIVED.

Không được chuyển NOT_VERIFIED thành PASSED nếu chưa có bằng chứng kiểm thử tương ứng.

## 12.3. Numerical Consistency

So sánh output giữa:

- Original PC Model.
- Converted PC Model.
- Generated C/C++ implementation.
- Actual Target Runtime.

Metrics:
- Absolute Error.
- Relative Error.
- Maximum Error.
- Mean Absolute Error.
- RMSE.
- Classification agreement.

Ngưỡng chấp nhận phải được cấu hình theo loại model, dữ liệu và ứng dụng. Không dùng một ngưỡng chung cho mọi model.

---

# 13. SECURITY AND RELIABILITY

- Plugin không được tự động thực thi khi chưa được người dùng cho phép.
- Toolchain được quản lý theo từng target.
- Không chạy compiler command từ cấu hình không được xác thực.
- Kiểm soát đường dẫn đầu vào và đầu ra.
- Không ghi đè firmware hoặc artifact ngoài phạm vi dự án.
- Kiểm soát version của model và runtime.
- Lưu log đầy đủ.
- Hỗ trợ hủy job.
- Không làm treo GUI khi training hoặc compiling.
- Tách các tiến trình nặng bằng worker/process khi phù hợp.
- Có khả năng phục hồi trạng thái job sau lỗi.

AI inference không được mặc định là thành phần điều khiển thời gian thực hoặc thành phần bảo vệ an toàn của hệ thống máy móc.

---

# 14. DEVELOPMENT ROADMAP

## Phase 01 – Core Application Architecture

- Application bootstrap.
- MainWindow.
- Navigation.
- Project Manager.
- Configuration.
- Logging.
- Event Bus.
- Task Manager.
- Plugin Foundation.
- Domain contracts.

## Phase 02 – Data Management

- CSV.
- Excel.
- NPY.
- Parquet.
- Image Dataset.
- Dataset validation.
- Dataset versioning.

## Phase 03 – Processing and Feature Engineering

- Signal Processing.
- Filtering.
- FFT.
- RMS.
- Windowing.
- Normalization.
- Feature Extraction.
- Processing Pipeline.

## Phase 04 – Classical ML

- Regression.
- Classification.
- Random Forest.
- SVM.
- XGBoost.
- Evaluation.

## Phase 05 – Deep Learning

- PyTorch.
- MLP.
- CNN.
- Training Monitor.
- Checkpoint.
- Resume.
- CPU/GPU.

## Phase 06 – Motion and Time Series

- Servo Dataset.
- Sensor Fusion.
- 1D-CNN.
- LSTM.
- GRU.
- Anomaly Detection.
- Time-series Benchmark.

## Phase 07 – Computer Vision

- Image Dataset.
- Classification.
- Object Detection.
- Augmentation.
- Inference.

## Phase 08 – AutoML and Experiment Management

- Hyperparameter Optimization.
- Optuna.
- Experiment Compare.
- Model Registry.
- Reproducibility.

## Phase 09 – Model Optimization and Conversion

- ONNX Export.
- LiteRT/TFLite.
- Quantization.
- Pruning.
- Operator Compatibility.
- Memory Estimation.
- Conversion Validation.

## Phase 10 – Cross-Platform Deployment

- Target Profile Manager.
- Runtime Adapter.
- C Backend.
- C++ Backend.
- Code Generator.
- Deployment Package.
- Compiler Adapter.
- STM32.
- ESP32.
- Raspberry Pi.
- Linux Edge.
- Desktop PC.
- Hardware Benchmark.

## Phase 11 – Remote Training and Plugin SDK

- Remote Worker.
- FastAPI.
- Artifact Transfer.
- Plugin SDK.
- Custom Target Adapter.
- Custom Runtime Adapter.

## Phase 12 – Integration and Release

- Full Regression.
- Performance Tests.
- Installation.
- Documentation.
- Deployment Examples.
- Release Pipeline.
- TinyML Studio 1.0.

---

# 15. MVP ACCEPTANCE CRITERIA

MVP phải chứng minh được tối thiểu hai workflow end-to-end.

## Workflow A – Motion Control

Servo/Sensor Dataset
    -> Processing
    -> Feature Engineering
    -> 1D-CNN or Classical ML
    -> Training
    -> Evaluation
    -> Optimization
    -> Deployment

Kiểm thử tối thiểu:
- PC inference.
- STM32 deployment.
- ESP32 deployment.
- Raspberry Pi deployment.

## Workflow B – Computer Vision

Image Dataset
    -> Preprocessing
    -> CNN/MobileNet
    -> Training
    -> Evaluation
    -> Optimization
    -> Deployment

Kiểm thử tối thiểu:
- PC inference.
- Raspberry Pi inference.
- Edge AI target nếu model và runtime tương thích.

## C/C++ Generation Acceptance

- Sinh được C source cho ít nhất một model được hỗ trợ.
- Sinh được C++ source cho ít nhất một model được hỗ trợ.
- Compile thành công bằng toolchain tương ứng.
- Inference output được so sánh với reference model.
- Có báo cáo RAM/Flash và benchmark.
- Có tài liệu tích hợp.

## Final Acceptance

Không coi sản phẩm hoàn thành chỉ vì GUI hoạt động hoặc file model đã được xuất.

Phải có:
- Unit Tests.
- Integration Tests.
- Conversion Tests.
- Code Generation Tests.
- Compiler Tests.
- Runtime Tests.
- Hardware Tests.
- Regression Tests.
- Documentation.

---

# 16. LONG-TERM PRODUCT DIRECTION

TinyML Studio hướng tới trở thành một AI Engineering IDE có thể sử dụng trong:

- Thiết kế và thử nghiệm thuật toán.
- Phân tích tín hiệu.
- Phát triển ứng dụng AI công nghiệp.
- Predictive Maintenance.
- Motion Intelligence.
- Computer Vision.
- Embedded AI.
- Edge AI.
- Industrial Automation.

Kiến trúc phải cho phép bổ sung board, chip, runtime, compiler, accelerator và thuật toán mới thông qua profile và adapter, không phải thay đổi toàn bộ hệ thống.

END OF SPECIFICATION – VERSION 2.0
