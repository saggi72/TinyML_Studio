"""Model artifact domain: formats, schemas, contracts, lifecycle, inspection."""

from tinyml.domain.model_artifact.artifact import (
    MODEL_SCHEMA_VERSION,
    ModelArtifact,
    ModelVersion,
)
from tinyml.domain.model_artifact.contracts import (
    REQUIRED_PARAMETERS,
    OperationType,
    PostprocessingContract,
    PostprocessingOperation,
    PostprocessingType,
    PreprocessingContract,
    PreprocessingOperation,
)
from tinyml.domain.model_artifact.deployment_contract import (
    CompatibilityStatus,
    DeploymentContract,
)
from tinyml.domain.model_artifact.formats import (
    BUILTIN_FORMATS,
    ModelFormat,
    ModelType,
    SupportStatus,
    get_builtin_format,
)
from tinyml.domain.model_artifact.inspector import (
    DependencyStatus,
    InspectionResult,
    InspectorMetadata,
    ModelInspector,
    ModelInspectorRegistry,
)
from tinyml.domain.model_artifact.lifecycle import (
    VALID_TRANSITIONS,
    ModelLifecycle,
    validate_lifecycle_transition,
)
from tinyml.domain.model_artifact.operators import ModelOperator, OperatorManifest
from tinyml.domain.model_artifact.quantization import (
    QuantizationMetadata,
    QuantizationType,
    TensorQuantization,
)
from tinyml.domain.model_artifact.repository import ModelArtifactRepository
from tinyml.domain.model_artifact.schemas import (
    DType,
    ModelInputSchema,
    ModelOutputSchema,
    SemanticType,
)
from tinyml.domain.model_artifact.validation import (
    ContractIssue,
    IssueSeverity,
    ModelValidationResult,
    ValidationStatus,
    ValidationType,
)

__all__ = [
    "BUILTIN_FORMATS",
    "MODEL_SCHEMA_VERSION",
    "REQUIRED_PARAMETERS",
    "VALID_TRANSITIONS",
    "CompatibilityStatus",
    "ContractIssue",
    "DType",
    "DependencyStatus",
    "DeploymentContract",
    "InspectionResult",
    "InspectorMetadata",
    "IssueSeverity",
    "ModelArtifact",
    "ModelArtifactRepository",
    "ModelFormat",
    "ModelInputSchema",
    "ModelInspector",
    "ModelInspectorRegistry",
    "ModelLifecycle",
    "ModelOperator",
    "ModelOutputSchema",
    "ModelType",
    "ModelValidationResult",
    "ModelVersion",
    "OperationType",
    "OperatorManifest",
    "PostprocessingContract",
    "PostprocessingOperation",
    "PostprocessingType",
    "PreprocessingContract",
    "PreprocessingOperation",
    "QuantizationMetadata",
    "QuantizationType",
    "SemanticType",
    "SupportStatus",
    "TensorQuantization",
    "ValidationStatus",
    "ValidationType",
    "get_builtin_format",
    "validate_lifecycle_transition",
]
