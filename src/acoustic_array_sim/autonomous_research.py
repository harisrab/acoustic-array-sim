from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

from acoustic_array_sim.analysis import simulate_scenario
from acoustic_array_sim.benchmark_suite import _default_manifest_path, _load_manifest, aggregate_results, scenario_metrics, weighted_score
from acoustic_array_sim.harness import FIXED_HARNESS
from acoustic_array_sim.results_ledger import append_ledger_entry
from acoustic_array_sim.scenario import load_scenario
from acoustic_array_sim.visualizer import write_world_visualizations


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", default=str(_default_manifest_path()))
    parser.add_argument("--methods", nargs="+", default=["gcc_phat", "srp_phat", "harmonic_beamformer"])
    parser.add_argument("--json-out", default=str(Path(__file__).resolve().parents[2] / "output" / "autonomous_research_results.json"))
    parser.add_argument("--export-configs", action="store_true")
    parser.add_argument("--config-dir", default=str(Path(__file__).resolve().parents[2] / "output" / "city_benchmark_configs"))
    args = parser.parse_args()

    manifest_path = Path(args.manifest)
    manifest = _load_manifest(manifest_path)
    scenario_entries = manifest["scenarios"]
    results: dict[str, dict[str, dict]] = {}
    json_out = Path(args.json_out)
    json_out.parent.mkdir(parents=True, exist_ok=True)

    if args.export_configs:
        for idx, entry in enumerate(scenario_entries, start=1):
            scenario = load_scenario(entry["path"])
            write_world_visualizations(scenario, Path(args.config_dir) / entry["name"])
            print(f"[config {idx}/{len(scenario_entries)}] {entry['name']}")

    for method in args.methods:
        method_results: dict[str, dict] = {}
        for idx, entry in enumerate(scenario_entries, start=1):
            scenario = load_scenario(entry["path"])
            scenario = copy.deepcopy(scenario)
            scenario.simulation.bearing_method = method
            state = simulate_scenario(scenario)
            metrics = scenario_metrics(state)
            metrics["score"] = weighted_score(metrics)
            metrics["split"] = entry["split"]
            metrics["tags"] = scenario.benchmark_tags
            method_results[entry["name"]] = metrics
            append_ledger_entry(
                {
                    "entry_type": "scenario_result",
                    "method": method,
                    "scenario_name": entry["name"],
                    "scenario_split": entry.get("split", "unspecified"),
                    "score": metrics["score"],
                    "fused_median_error_m": metrics["fused_median_error_m"],
                    "fused_p75_error_m": metrics["fused_p75_error_m"],
                    "fused_p90_error_m": metrics["fused_p90_error_m"],
                    "fused_clipped_mean_error_m": metrics["fused_clipped_mean_error_m"],
                    "dropout_rate": metrics["dropout_rate"],
                    "false_confidence_rate": metrics["false_confidence_rate"],
                    "mutable_surface": "per-node estimator / fusion / confidence",
                }
            )
            payload = {
                "manifest": str(manifest_path),
                "harness": FIXED_HARNESS,
                "methods": args.methods,
                "results": {**results, method: method_results},
            }
            json_out.write_text(json.dumps(payload, indent=2))
            print(
                f"[{method} {idx}/{len(scenario_entries)}] {entry['name']} "
                f"score={metrics['score']:.2f} mean={metrics['fused_mean_error_m']:.1f} "
                f"p90={metrics['fused_p90_error_m']:.1f}"
            )
        results[method] = method_results

    aggregate = aggregate_results(results, manifest)
    winner = min(aggregate.items(), key=lambda item: item[1]["promoted_score"])[0]
    payload = {
        "manifest": str(manifest_path),
        "harness": FIXED_HARNESS,
        "methods": args.methods,
        "results": results,
        "aggregate": aggregate,
        "winner": winner,
    }
    json_out.write_text(json.dumps(payload, indent=2))
    append_ledger_entry(
        {
            "entry_type": "benchmark_summary",
            "manifest": str(manifest_path),
            "methods": args.methods,
            "winner": winner,
            "aggregate": aggregate,
        }
    )

    print("Winner:", winner)
    for method, metrics in sorted(aggregate.items(), key=lambda item: item[1]["promoted_score"]):
        print(
            method,
            "promoted",
            round(metrics["promoted_score"], 3),
            "dev",
            round(metrics["dev"]["score"], 3),
            "holdout",
            round(metrics["holdout"]["score"], 3),
        )


if __name__ == "__main__":
    main()
