# ADP-M02 — DEPLOYMENT CONTRACT

**Date:** 2026-12-09

---

## 1. Purpose

A deployment contract is the agreement between Model Studio and Embedded Deployment. It
states exactly what a model version needs and what it will run on — without claiming
compatibility that has not been verified.

## 2. Fields

| Field | Meaning |
|---|---|
| `contract_id` | Unique contract id |
| `contract_version` | Contract schema version (≥ 1) |
| `model_id` / `model_version` | The model version this contract covers |
| `target_id` | ADP-M01 target (may be unset) |
| `runtime_id` | Runtime (may be unset) |
| `input_schema` / `output_schema` | Tensor contracts |
| `preprocessing_contract` / `postprocessing_contract` | Data contracts |
| `execution_mode` | BARE_METAL / FREERTOS (may be unset) |
| `model_storage_mode` | EMBEDDED_MODEL / INTERNAL_FLASH / ... (may be unset) |
| `memory_constraints` | RAM/flash budget requirements |
| `operator_manifest` | Operators the runtime must support |
| `quantization_metadata` | Quantization parameters |
| `validation_requirements` | Required validation steps |
| `compatibility_status` | PENDING by default |

## 3. Compatibility Status

| Status | When |
|---|---|
| `PENDING` | Default — no analysis has run |
| `NOT_VERIFIED` | Analysis attempted but inconclusive |
| `COMPATIBLE` | **Only** a real analysis may set this (ADP-M03+) |
| `COMPATIBLE_WITH_WARNINGS` | Same restriction |
| `INCOMPATIBLE` | A real analysis found a blocker |

`DeploymentContractService.set_compatibility_status()` **refuses** to set `COMPATIBLE` or
`COMPATIBLE_WITH_WARNINGS` in ADP-M02 and raises `MODEL_COMPATIBILITY_NOT_COMPUTED`.

## 4. Validation

`ContractValidator.validate_deployment_contract()` checks:

- Contract input/output shapes match the model.
- Compatibility status is not falsely claimed (warning if it is).

It does **not** compute compatibility.

## 5. Update Semantics

`update_contract()` may set target/runtime/execution mode/storage mode/memory constraints.
Any update resets `compatibility_status` to `PENDING`, because a changed target invalidates
a previous verdict.

## 6. Relationship to ADP-M01

| ADP-M01 | ADP-M02 |
|---|---|
| `TargetProfile.effective_capabilities` | Contract `target_id` reference |
| `CapabilityService.check_*` | Future compatibility analysis (ADP-M03) |
| `TargetProfile.effective_resources` | Contract `memory_constraints` comparison |

ADP-M02 stores the reference; ADP-M03 will perform the analysis.

## 7. Example

```python
contract = deployment_contract_service.create_contract(
    model_id=model.model_id,
    model_version=1,
    target_id="stm32f407-discovery-target",
)
# compatibility_status == PENDING

result = deployment_contract_service.validate_contract(contract.contract_id)
# PASSED — shapes align, no false compatibility claim

deployment_contract_service.export_contract(contract, Path("contract.json"))
```

## 8. Limitations

- No runtime selection.
- No compatibility computation.
- No conversion or quantization execution.
- No firmware build or deployment.
