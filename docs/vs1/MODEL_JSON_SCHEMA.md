# Model JSON Schema

**Version:** VS1-A · MODEL_JSON_SCHEMA_VERSION = 1

Model được export sang JSON tường minh. **Không pickle, không joblib, không eval.**

---

## 1. Decision Tree

```json
{
  "schema_version": 1,
  "kind": "decision_tree",
  "class_names": ["bearing", "imbalance", "looseness", "normal"],
  "feature": [-2, 5, 12, ...],
  "threshold": [0.123, -0.456, ...],
  "left": [1, 2, -1, ...],
  "right": [3, 4, -1, ...],
  "value": [[0.1, 0.2, 0.3, 0.4], ...]
}
```

| Field | Ý nghĩa |
|---|---|
| `feature[i]` | Feature index tại node i (-2 = leaf) |
| `threshold[i]` | Ngưỡng so sánh |
| `left[i]` / `right[i]` | Node con (-1 = không có) |
| `value[i][c]` | Trọng số class c tại node i |

## 2. Random Forest

```json
{
  "schema_version": 1,
  "kind": "random_forest",
  "class_names": [...],
  "trees": [
    {"feature": [...], "threshold": [...], "left": [...], "right": [...], "value": [...]}
  ]
}
```

## 3. Logistic Regression

```json
{
  "schema_version": 1,
  "kind": "logistic_regression",
  "class_names": [...],
  "coef": [[0.1, 0.2, ...], ...],
  "intercept": [0.5, -0.3, ...]
}
```

## 4. MLP

```json
{
  "schema_version": 1,
  "kind": "mlp",
  "class_names": [...],
  "activation": "relu",
  "coefs": [[[...]], [[...]]],
  "intercepts": [[...], [...]]
}
```

## 5. Pure-Python prediction

`predict_from_json(model_json, features)` trong `application/pipeline/training.py`
tái tạo dự đoán **không cần sklearn**. Test bắt buộc: JSON predictions == sklearn predictions
trên test set.

## 6. Artifact hash

`TrainingResult.artifact_hash()` = SHA-256 của JSON canonical. Dùng làm `artifact_sha256`
trong manifest và ADP-M02 `ModelArtifact`.

## 7. OperatorManifest cho classical models

| Model | Operators |
|---|---|
| decision_tree | `TREE_ENSEMBLE` |
| random_forest | `TREE_ENSEMBLE` |
| logistic_regression | `LINEAR`, `SOFTMAX` |
| mlp | `DENSE`, `RELU`, `SOFTMAX` |

## 8. Bảo mật

- Không deserialize object thực thi được.
- JSON được parse như dữ liệu thuần.
- Không có `__reduce__`, không có code trong model file.
