"""Extract key numbers from the VS1-B results folder for the report."""

import json
import pathlib

results = pathlib.Path(__file__).resolve().parents[1] / "docs" / "vs1b" / "results"

metrics = json.loads((results / "metrics.json").read_text(encoding="utf-8"))
print(
    "accuracy:", round(metrics["accuracy"], 4),
    "macro_f1:", round(metrics["macro_f1"], 4),
    "json_agree:", round(metrics["json_roundtrip_agreement"], 4),
)

parity = json.loads((results / "parity_report.json").read_text(encoding="utf-8"))
print(
    "parity:", parity["status"],
    "agree:", parity["class_agreement"],
    "unexplained:", parity["unexplained_mismatches"],
)
print("max_feat_err:", max(f["max_abs_error"] for f in parity["feature_results"]))

for variant in ("O2", "Os"):
    static = json.loads((results / f"static_report_{variant}.json").read_text(encoding="utf-8"))
    sections = static["sections"]
    print(
        f"{variant}: text={sections['text']} data={sections['data']} "
        f"bss={sections['bss']} flash={sections['flash_total']} ram={sections['ram_total']}"
    )

manifest = json.loads((results / "manifest.json").read_text(encoding="utf-8"))
estimate = manifest["resource_estimate"]
print("flash_data:", estimate["flash_data_bytes"], "ram_static:", estimate["ram_static_bytes"])
print("ram_breakdown:", estimate["ram_breakdown"])
print("spec_hash:", manifest["spec_hash"][:16])
print("artifact_sha256:", manifest["artifact_sha256"][:16])
