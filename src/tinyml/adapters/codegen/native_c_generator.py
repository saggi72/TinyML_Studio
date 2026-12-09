"""Native C code generation for classical models (ADP-M06 subset).

Deterministic: same model JSON + pipeline spec + generator version gives byte-identical C.
Trees are emitted as data tables plus a loop, not nested if-chains.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tinyml.core.exceptions import TinyMLException

GENERATOR_VERSION = "vs1-a-1.0.0"

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"


class CodegenError(TinyMLException):
    """Code generation failure."""

    default_code = "CODEGEN_ERROR"


@dataclass(frozen=True)
class GeneratedFiles:
    """Paths of generated C files."""

    header: Path
    model: Path
    data: Path
    dsp_c: Path
    dsp_h: Path

    def all_files(self) -> tuple[Path, ...]:
        return (self.header, self.model, self.data, self.dsp_c, self.dsp_h)


def sanitize_identifier(name: str) -> str:
    """Turn a user-provided name into a safe C identifier."""
    cleaned = re.sub(r"[^0-9a-zA-Z_]", "_", name)
    if not cleaned or cleaned[0].isdigit():
        cleaned = f"_{cleaned}"
    return cleaned.lower()


def _header_comment(artifact_hash: str, spec_hash: str) -> str:
    return (
        f"/* TinyML Studio generated file — DO NOT EDIT.\n"
        f" * Generator version: {GENERATOR_VERSION}\n"
        f" * Artifact SHA-256: {artifact_hash}\n"
        f" * Spec hash: {spec_hash}\n"
        f" */\n"
    )


def _format_float(value: float) -> str:
    """Format a float for C, avoiding MSVC 'bad suffix' on integer-looking literals."""
    if value != value or value in (float("inf"), float("-inf")):
        return "0.0f"
    if abs(value) > 1e30:
        return "0.0f"
    text = f"{value:.9g}"
    if "." not in text and "e" not in text and "E" not in text:
        text += ".0"
    return f"{text}f"


def _emit_tree_table(tree: dict[str, Any], prefix: str) -> str:
    feature = ", ".join(str(v) for v in tree["feature"])
    threshold = ", ".join(_format_float(v) for v in tree["threshold"])
    left = ", ".join(str(v) for v in tree["left"])
    right = ", ".join(str(v) for v in tree["right"])
    values = []
    for row in tree["value"]:
        values.append("{" + ", ".join(_format_float(v) for v in row) + "}")
    value_block = ",\n    ".join(values)
    return (
        f"const int16_t {prefix}_feature[] = {{{feature}}};\n"
        f"const float {prefix}_threshold[] = {{{threshold}}};\n"
        f"const int16_t {prefix}_left[] = {{{left}}};\n"
        f"const int16_t {prefix}_right[] = {{{right}}};\n"
        f"const float {prefix}_value[][{len(tree['value'][0])}] = {{\n"
        f"    {value_block}\n"
        f"}};\n"
    )


def _emit_model_data(model_json: dict[str, Any], artifact_hash: str, spec_hash: str) -> str:
    kind = model_json["kind"]
    class_names = model_json["class_names"]
    lines = [
        _header_comment(artifact_hash, spec_hash),
        '#include "tinyml_model_data.h"',
        "",
        f"const int tinyml_class_count = {len(class_names)};",
        "const char *const tinyml_class_names[] = {"
        + ", ".join(f'"{sanitize_identifier(name)}"' for name in class_names)
        + "};",
        "",
    ]
    if kind == "decision_tree":
        lines.append(_emit_tree_table(model_json, "tinyml_tree0"))
    elif kind == "random_forest":
        # Flatten all trees into single arrays with per-tree offsets so the C side needs
        # no pointer tables.
        all_feature: list[int] = []
        all_threshold: list[float] = []
        all_left: list[int] = []
        all_right: list[int] = []
        all_value: list[list[float]] = []
        offsets: list[int] = []
        for tree in model_json["trees"]:
            offsets.append(len(all_feature))
            all_feature.extend(tree["feature"])
            all_threshold.extend(tree["threshold"])
            all_left.extend(tree["left"])
            all_right.extend(tree["right"])
            all_value.extend(tree["value"])
        n_classes = len(class_names)
        lines.append(
            "const int tinyml_tree_offsets[] = {"
            + ", ".join(str(v) for v in offsets)
            + "};"
        )
        lines.append(
            "const int16_t tinyml_tree_feature[] = {"
            + ", ".join(str(v) for v in all_feature)
            + "};"
        )
        lines.append(
            "const float tinyml_tree_threshold[] = {"
            + ", ".join(_format_float(v) for v in all_threshold)
            + "};"
        )
        lines.append(
            "const int16_t tinyml_tree_left[] = {"
            + ", ".join(str(v) for v in all_left)
            + "};"
        )
        lines.append(
            "const int16_t tinyml_tree_right[] = {"
            + ", ".join(str(v) for v in all_right)
            + "};"
        )
        value_rows = ",\n    ".join(
            "{" + ", ".join(_format_float(v) for v in row) + "}" for row in all_value
        )
        lines.append(
            f"const float tinyml_tree_value[][{n_classes}] = {{\n    {value_rows}\n}};"
        )
        lines.append(f"const int tinyml_tree_count = {len(model_json['trees'])};")
    elif kind == "logistic_regression":
        coef = model_json["coef"]
        intercept = model_json["intercept"]
        if isinstance(coef[0], list):
            n_features = len(coef[0])
            rows = ",\n    ".join(
                "{" + ", ".join(_format_float(v) for v in row) + "}" for row in coef
            )
            lines.append(f"const float tinyml_coef[][{n_features}] = {{\n    {rows}\n}};")
        else:
            lines.append(
                "const float tinyml_coef[][1] = {{"
                + ", ".join(_format_float(v) for v in coef)
                + "}};"
            )
        lines.append(
            "const float tinyml_intercept[] = {"
            + ", ".join(_format_float(v) for v in intercept)
            + "};"
        )
    elif kind == "mlp":
        # VS1-A.1 F1: refuse MLP everywhere, not just in the model body.
        raise CodegenError(
            "MLP C code generation is NOT_IMPLEMENTED (VS1-A.1 F1)",
            code="CODEGEN_MODEL_UNSUPPORTED",
            context={"kind": kind},
        )
    else:
        raise CodegenError(
            f"Unsupported model kind for C generation: {kind}",
            code="CODEGEN_MODEL_UNSUPPORTED",
        )
    return "\n".join(lines) + "\n"


def _emit_model_data_header(model_json: dict[str, Any], artifact_hash: str, spec_hash: str) -> str:
    kind = model_json["kind"]
    lines = [
        _header_comment(artifact_hash, spec_hash),
        "#ifndef TINYML_MODEL_DATA_H",
        "#define TINYML_MODEL_DATA_H",
        "",
        "#include <stdint.h>",
        "",
        "extern const int tinyml_class_count;",
        "extern const char *const tinyml_class_names[];",
    ]
    if kind == "decision_tree":
        lines.append("extern const int16_t tinyml_tree0_feature[];")
        lines.append("extern const float tinyml_tree0_threshold[];")
        lines.append("extern const int16_t tinyml_tree0_left[];")
        lines.append("extern const int16_t tinyml_tree0_right[];")
        lines.append("extern const float tinyml_tree0_value[][4];")
    elif kind == "random_forest":
        lines.append("extern const int tinyml_tree_offsets[];")
        lines.append("extern const int16_t tinyml_tree_feature[];")
        lines.append("extern const float tinyml_tree_threshold[];")
        lines.append("extern const int16_t tinyml_tree_left[];")
        lines.append("extern const int16_t tinyml_tree_right[];")
        lines.append("extern const float tinyml_tree_value[][4];")
        lines.append("extern const int tinyml_tree_count;")
    elif kind == "logistic_regression":
        n_features = len(model_json["coef"][0]) if isinstance(model_json["coef"][0], list) else 1
        lines.append(f"extern const float tinyml_coef[][{n_features}];")
        lines.append("extern const float tinyml_intercept[];")
    elif kind == "mlp":
        # VS1-A.1 F1: refuse MLP everywhere.
        raise CodegenError(
            "MLP C code generation is NOT_IMPLEMENTED (VS1-A.1 F1)",
            code="CODEGEN_MODEL_UNSUPPORTED",
            context={"kind": kind},
        )
    lines.extend(["", "#endif /* TINYML_MODEL_DATA_H */", ""])
    return "\n".join(lines)


def _emit_model_header(artifact_hash: str, spec_hash: str) -> str:
    return (
        _header_comment(artifact_hash, spec_hash)
        + """
#ifndef TINYML_MODEL_H
#define TINYML_MODEL_H

#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Export macro: MSVC needs __declspec(dllexport) when building a DLL for host parity. */
#if defined(_WIN32) && defined(TINYML_BUILD_DLL)
#define TINYML_API __declspec(dllexport)
#else
#define TINYML_API
#endif

/* Run the full pipeline: DSP features -> normalization -> model -> scores.
 * Returns 0 on success, negative on invalid arguments. */
TINYML_API int tinyml_pipeline_run(const float *window, size_t n_samples, size_t n_channels,
                                   float *scores, size_t n_classes);

/* Run the model stage only: normalized features -> scores (VS1-B 5.2).
 * Lets stages be timed and tested separately. Same return-code conventions. */
TINYML_API int tinyml_predict_from_features(const float *features, float *scores,
                                            size_t n_classes);

/* Convenience wrapper returning the predicted class index, or a negative error code. */
TINYML_API int tinyml_predict_class(const float *window, size_t n_samples, size_t n_channels);

#ifdef __cplusplus
}
#endif

#endif /* TINYML_MODEL_H */
"""
    )


def _emit_model_c(
    model_json: dict[str, Any],
    artifact_hash: str,
    spec_hash: str,
    normalization: dict[str, Any],
    n_features: int,
) -> str:
    kind = model_json["kind"]
    mean = normalization.get("mean", [0.0] * n_features)
    std = normalization.get("std", [1.0] * n_features)
    mean_values = ", ".join(_format_float(v) for v in mean)
    std_values = ", ".join(_format_float(v) for v in std)

    if kind == "decision_tree":
        predict_body = """
static int tinyml__tree_predict(const float *features) {
    int node = 0;
    while (tinyml_tree0_left[node] != -1) {
        if (features[tinyml_tree0_feature[node]] <= tinyml_tree0_threshold[node]) {
            node = tinyml_tree0_left[node];
        } else {
            node = tinyml_tree0_right[node];
        }
    }
    {
        int best = 0;
        int c;
        for (c = 1; c < tinyml_class_count; ++c) {
            if (tinyml_tree0_value[node][c] > tinyml_tree0_value[node][best]) {
                best = c;
            }
        }
        return best;
    }
}
"""
    elif kind == "random_forest":
        predict_body = """
static int tinyml__tree_predict_single(int tree, const float *features) {
    int base = tinyml_tree_offsets[tree];
    int node = 0;
    while (tinyml_tree_left[base + node] != -1) {
        if (features[tinyml_tree_feature[base + node]] <= tinyml_tree_threshold[base + node]) {
            node = tinyml_tree_left[base + node];
        } else {
            node = tinyml_tree_right[base + node];
        }
    }
    {
        int best = 0;
        int c;
        for (c = 1; c < tinyml_class_count; ++c) {
            if (tinyml_tree_value[base + node][c] > tinyml_tree_value[base + node][best]) {
                best = c;
            }
        }
        return best;
    }
}

static int tinyml__forest_predict(const float *features, int *votes) {
    int t, c, best = 0;
    for (c = 0; c < tinyml_class_count; ++c) {
        votes[c] = 0;
    }
    for (t = 0; t < tinyml_tree_count; ++t) {
        votes[tinyml__tree_predict_single(t, features)] += 1;
    }
    for (c = 1; c < tinyml_class_count; ++c) {
        if (votes[c] > votes[best]) {
            best = c;
        }
    }
    return best;
}
"""
    elif kind == "logistic_regression":
        predict_body = """
static float g_scores[32];

static void tinyml__linear_scores(const float *features, float *scores) {
    int c, f;
    for (c = 0; c < tinyml_class_count; ++c) {
        float total = tinyml_intercept[c];
        for (f = 0; f < TINYML_FEATURE_TOTAL; ++f) {
            total += tinyml_coef[c][f] * features[f];
        }
        scores[c] = total;
    }
}
"""
    elif kind == "mlp":
        # VS1-A.1 F1: MLP C forward pass is not implemented. Refuse rather than emit a
        # function that silently returns wrong values (simulated success is forbidden).
        raise CodegenError(
            "MLP C code generation is NOT_IMPLEMENTED (VS1-A.1 F1)",
            code="CODEGEN_MODEL_UNSUPPORTED",
            context={"kind": kind},
        )
    else:
        raise CodegenError(
            f"Unsupported model kind for C generation: {kind}",
            code="CODEGEN_MODEL_UNSUPPORTED",
        )

    return (
        _header_comment(artifact_hash, spec_hash)
        + f"""
#include "tinyml_model.h"
#include "tinyml_model_data.h"
#include "tinyml_dsp.h"

#include <math.h>

#define TINYML_FEATURE_TOTAL {n_features}
#define TINYML_FEATURE_PER_CHANNEL (TINYML_FEATURE_COUNT + TINYML_FFT_BAND_COUNT)

static const float tinyml_norm_mean[TINYML_FEATURE_TOTAL] = {{{mean_values}}};
static const float tinyml_norm_std[TINYML_FEATURE_TOTAL] = {{{std_values}}};

static float g_features[TINYML_FEATURE_TOTAL];
{predict_body}
int tinyml_pipeline_run(const float *window, size_t n_samples, size_t n_channels,
                        float *scores, size_t n_classes) {{
    size_t channel, f;
    static const float band_edges[TINYML_FFT_BAND_COUNT + 1] =
        {{0.0f, 100.0f, 300.0f, 700.0f, 1500.0f}};
    if (window == NULL || scores == NULL) {{
        return -1;
    }}
    if (n_channels * TINYML_FEATURE_PER_CHANNEL != TINYML_FEATURE_TOTAL) {{
        return -2;
    }}
    if (n_classes != (size_t)tinyml_class_count) {{
        return -3;
    }}
    for (channel = 0; channel < n_channels; ++channel) {{
        float channel_signal[TINYML_FFT_LENGTH];
        size_t i;
        size_t limit = (n_samples < TINYML_FFT_LENGTH) ? n_samples : TINYML_FFT_LENGTH;
        for (i = 0; i < limit; ++i) {{
            channel_signal[i] = window[i * n_channels + channel];
        }}
        if (tinyml_dsp_extract_channel(channel_signal, n_samples, 1000.0f, band_edges,
                                       &g_features[channel * TINYML_FEATURE_PER_CHANNEL]) != 0) {{
            return -4;
        }}
    }}
    for (f = 0; f < TINYML_FEATURE_TOTAL; ++f) {{
        g_features[f] = (g_features[f] - tinyml_norm_mean[f]) / tinyml_norm_std[f];
    }}
"""
        + (
            """    {
        int votes[32];
        int best = tinyml__forest_predict(g_features, votes);
        size_t c;
        for (c = 0; c < n_classes; ++c) {
            scores[c] = (float)votes[c];
        }
        return best;
    }
"""
            if kind == "random_forest"
            else """    {
        int best = tinyml__tree_predict(g_features);
        size_t c;
        for (c = 0; c < n_classes; ++c) {
            scores[c] = (c == (size_t)best) ? 1.0f : 0.0f;
        }
        return best;
    }
"""
            if kind == "decision_tree"
            else """    {
        int c, best = 0;
        tinyml__linear_scores(g_features, g_scores);
        for (c = 0; c < tinyml_class_count; ++c) {
            scores[c] = g_scores[c];
            if (g_scores[c] > g_scores[best]) {
                best = c;
            }
        }
        return best;
    }
"""
            if kind == "logistic_regression"
            else """    {
        int c, best = 0;
        tinyml__mlp_scores(g_features, g_scores);
        for (c = 0; c < tinyml_class_count; ++c) {
            scores[c] = g_scores[c];
            if (g_scores[c] > g_scores[best]) {
                best = c;
            }
        }
        return best;
    }
"""
        )
        + """}

int tinyml_predict_from_features(const float *features, float *scores, size_t n_classes) {
    size_t f;
    if (features == NULL || scores == NULL) {
        return -1;
    }
    if (n_classes != (size_t)tinyml_class_count) {
        return -3;
    }
    for (f = 0; f < TINYML_FEATURE_TOTAL; ++f) {
        g_features[f] = (features[f] - tinyml_norm_mean[f]) / tinyml_norm_std[f];
    }
"""
        + (
            """    {
        int votes[32];
        int best = tinyml__forest_predict(g_features, votes);
        size_t c;
        for (c = 0; c < n_classes; ++c) {
            scores[c] = (float)votes[c];
        }
        return best;
    }
"""
            if kind == "random_forest"
            else """    {
        int best = tinyml__tree_predict(g_features);
        size_t c;
        for (c = 0; c < n_classes; ++c) {
            scores[c] = (c == (size_t)best) ? 1.0f : 0.0f;
        }
        return best;
    }
"""
            if kind == "decision_tree"
            else """    {
        int c, best = 0;
        tinyml__linear_scores(g_features, g_scores);
        for (c = 0; c < tinyml_class_count; ++c) {
            scores[c] = g_scores[c];
            if (g_scores[c] > g_scores[best]) {
                best = c;
            }
        }
        return best;
    }
"""
        )
        + """}

int tinyml_predict_class(const float *window, size_t n_samples, size_t n_channels) {
    float scores[32];
    int result = tinyml_pipeline_run(window, n_samples, n_channels, scores,
                                     (size_t)tinyml_class_count);
    return result;
}
"""
    )


def generate_native_c(
    model_json: dict[str, Any],
    normalization: dict[str, Any],
    n_features: int,
    output_dir: Path,
    *,
    artifact_hash: str,
    spec_hash: str,
) -> GeneratedFiles:
    """Generate all C files deterministically."""
    output_dir.mkdir(parents=True, exist_ok=True)
    src_dir = output_dir / "src"
    src_dir.mkdir(exist_ok=True)

    header = src_dir / "tinyml_model.h"
    model = src_dir / "tinyml_model.c"
    data = src_dir / "tinyml_model_data.c"
    data_header = src_dir / "tinyml_model_data.h"
    dsp_c = src_dir / "tinyml_dsp.c"
    dsp_h = src_dir / "tinyml_dsp.h"

    header.write_text(_emit_model_header(artifact_hash, spec_hash), encoding="utf-8")
    model.write_text(
        _emit_model_c(model_json, artifact_hash, spec_hash, normalization, n_features),
        encoding="utf-8",
    )
    data.write_text(_emit_model_data(model_json, artifact_hash, spec_hash), encoding="utf-8")
    data_header.write_text(
        _emit_model_data_header(model_json, artifact_hash, spec_hash), encoding="utf-8"
    )
    dsp_c.write_text(
        (TEMPLATES_DIR / "tinyml_dsp.c").read_text(encoding="utf-8"), encoding="utf-8"
    )
    dsp_h.write_text(
        (TEMPLATES_DIR / "tinyml_dsp.h").read_text(encoding="utf-8"), encoding="utf-8"
    )

    return GeneratedFiles(
        header=header, model=model, data=data, dsp_c=dsp_c, dsp_h=dsp_h
    )


def compute_generated_hash(files: GeneratedFiles) -> str:
    """Hash of all generated file contents (determinism check)."""
    digest = hashlib.sha256()
    for path in sorted(files.all_files()):
        digest.update(path.name.encode("utf-8"))
        digest.update(path.read_bytes())
    return digest.hexdigest()


def model_json_hash(model_json: dict[str, Any]) -> str:
    payload = json.dumps(model_json, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
