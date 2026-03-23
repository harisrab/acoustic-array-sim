from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]

FIXED_HARNESS = {
    "harness_version": "2026-03-23-v1",
    "primary_score": "3d_localization_robust",
    "target_metric": "3d displacement between predicted and true drone position",
    "fixed_artifacts": {
        "city_manifest": str(ROOT / "examples" / "city_benchmark" / "manifest.json"),
        "density_manifest": str(ROOT / "examples" / "density_sweep" / "manifest.json"),
        "results_ledger": str(ROOT / "research_logs" / "2026-03-23-localization" / "results_ledger.jsonl"),
    },
    "fixed_components": [
        "scenario manifests",
        "scoring function",
        "dev/holdout split",
        "output schema",
        "plotting/export code",
    ],
    "mutable_surfaces": [
        "node design / node geometry",
        "per-node estimator",
        "fusion logic",
        "confidence calibration",
    ],
}
