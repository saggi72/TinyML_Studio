"""Native C code generation (ADP-M06 subset)."""

from tinyml.adapters.codegen.native_c_generator import (
    GENERATOR_VERSION,
    CodegenError,
    GeneratedFiles,
    compute_generated_hash,
    generate_native_c,
    model_json_hash,
    sanitize_identifier,
)

__all__ = [
    "GENERATOR_VERSION",
    "CodegenError",
    "GeneratedFiles",
    "compute_generated_hash",
    "generate_native_c",
    "model_json_hash",
    "sanitize_identifier",
]
