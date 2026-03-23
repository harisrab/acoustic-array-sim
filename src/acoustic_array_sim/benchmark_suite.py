from __future__ import annotations

import argparse
import copy
import os
import json
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np

from acoustic_array_sim.analysis import simulate_scenario
from acoustic_array_sim.scenario import load_scenario
from acoustic_array_sim.visualizer import write_world_visualizations


def scenario_metrics(state) -> dict:
    valid = ~np.isnan(state.fused_estimate_xyz[:, 0])
    valid_err = state.fused_estimate_error_m[valid]
    valid_conf = state.fused_estimate_confidence[valid]
    if len(valid_err):
        p75 = float(np.percentile(valid_err, 75))
        p90 = float(np.percentile(valid_err, 90))
        clip_p95 = float(np.percentile(valid_err, 95))
        clipped_mean = float(np.mean(np.clip(valid_err, None, clip_p95)))
    else:
        p75 = float("inf")
        p90 = float("inf")
        clip_p95 = float("inf")
        clipped_mean = float("inf")

    true_step = np.linalg.norm(np.diff(state.source_positions, axis=0), axis=1)
    if np.count_nonzero(valid) >= 2:
        fused_valid = state.fused_estimate_xyz[valid]
        est_step = np.linalg.norm(np.diff(fused_valid, axis=0), axis=1)
        true_step_valid = true_step[np.where(valid[:-1] & valid[1:])[0]]
        if len(est_step) and len(true_step_valid):
            jitter = float(np.mean(np.abs(est_step - true_step_valid[: len(est_step)])))
        else:
            jitter = float("inf")
    else:
        jitter = float("inf")

    false_conf = (valid_conf > 0.6) & (valid_err > 250.0)
    return {
        "fused_valid_ratio": float(np.mean(valid)),
        "fused_mean_error_m": float(np.mean(valid_err)) if len(valid_err) else float("inf"),
        "fused_clipped_mean_error_m": clipped_mean,
        "fused_median_error_m": float(np.median(valid_err)) if len(valid_err) else float("inf"),
        "fused_p75_error_m": p75,
        "fused_p90_error_m": p90,
        "fused_p95_error_m": clip_p95,
        "track_jitter_m_per_step": jitter,
        "dropout_rate": float(1.0 - np.mean(valid)),
        "false_confidence_rate": float(np.mean(false_conf)) if len(valid_err) else 1.0,
        "node_mean_bearing_error_deg": {
            node.node_id: float(np.mean(node.bearing_error_deg))
            for node in state.nodes
        },
        "node_median_bearing_error_deg": {
            node.node_id: float(np.median(node.bearing_error_deg))
            for node in state.nodes
        },
        "node_mean_confidence": {
            node.node_id: float(np.mean(node.bearing_confidence))
            for node in state.nodes
        },
    }


def weighted_score(metrics: dict) -> float:
    dropout_penalty = 400.0 * metrics["dropout_rate"]
    false_conf_penalty = 250.0 * metrics["false_confidence_rate"]
    return float(
        0.10 * metrics["fused_clipped_mean_error_m"]
        + 0.40 * metrics["fused_median_error_m"]
        + 0.15 * metrics["fused_p75_error_m"]
        + 0.15 * metrics["fused_p90_error_m"]
        + 0.10 * float(np.mean(list(metrics["node_mean_bearing_error_deg"].values())))
        + 0.10 * metrics["track_jitter_m_per_step"]
        + 0.05 * dropout_penalty
        + 0.05 * false_conf_penalty
    )


def _run_one(entry: dict, method: str) -> tuple[str, dict]:
    scenario = load_scenario(entry["path"])
    scenario = copy.deepcopy(scenario)
    scenario.simulation.bearing_method = method
    state = simulate_scenario(scenario)
    metrics = scenario_metrics(state)
    metrics["score"] = weighted_score(metrics)
    metrics["split"] = entry["split"]
    metrics["tags"] = scenario.benchmark_tags
    return entry["name"], metrics


def _default_manifest_path() -> Path:
    return Path(__file__).resolve().parents[2] / "examples" / "city_benchmark" / "manifest.json"


def _load_manifest(path: Path) -> dict:
    return json.loads(path.read_text())


def _split_names(manifest: dict, split: str) -> list[str]:
    return [entry["name"] for entry in manifest["scenarios"] if entry["split"] == split]


def aggregate_results(results: dict[str, dict[str, dict]], manifest: dict) -> dict[str, dict]:
    aggregate: dict[str, dict] = {}
    dev_names = set(_split_names(manifest, "dev"))
    holdout_names = set(_split_names(manifest, "holdout"))

    for method, method_results in results.items():
        aggregate[method] = {}
        for split_name, scenario_names in [("dev", dev_names), ("holdout", holdout_names)]:
            split_results = [result for name, result in method_results.items() if name in scenario_names]
            scores = [weighted_score(result) for result in split_results]
            aggregate[method][split_name] = {
                "avg_fused_mean_error_m": float(np.mean([r["fused_mean_error_m"] for r in split_results])),
                "avg_fused_clipped_mean_error_m": float(np.mean([r["fused_clipped_mean_error_m"] for r in split_results])),
                "avg_fused_median_error_m": float(np.mean([r["fused_median_error_m"] for r in split_results])),
                "avg_fused_p75_error_m": float(np.mean([r["fused_p75_error_m"] for r in split_results])),
                "avg_fused_p90_error_m": float(np.mean([r["fused_p90_error_m"] for r in split_results])),
                "avg_track_jitter_m_per_step": float(np.mean([r["track_jitter_m_per_step"] for r in split_results])),
                "avg_dropout_rate": float(np.mean([r["dropout_rate"] for r in split_results])),
                "avg_false_confidence_rate": float(np.mean([r["false_confidence_rate"] for r in split_results])),
                "avg_valid_ratio": float(np.mean([r["fused_valid_ratio"] for r in split_results])),
                "score": float(np.mean(scores)),
            }
        aggregate[method]["promoted_score"] = float(
            0.65 * aggregate[method]["dev"]["score"] + 0.35 * aggregate[method]["holdout"]["score"]
        )
    return aggregate


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", default=str(_default_manifest_path()))
    parser.add_argument("--methods", nargs="+", default=["gcc_phat", "srp_phat", "harmonic_beamformer"])
    parser.add_argument("--json-out", default=str(Path(__file__).resolve().parents[2] / "output" / "city_benchmark_results.json"))
    parser.add_argument("--export-configs", action="store_true")
    parser.add_argument("--config-dir", default=str(Path(__file__).resolve().parents[2] / "output" / "city_benchmark_configs"))
    parser.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    args = parser.parse_args()

    manifest_path = Path(args.manifest)
    manifest = _load_manifest(manifest_path)
    scenario_entries = manifest["scenarios"]
    results: dict[str, dict[str, dict]] = {}

    if args.export_configs:
        for entry in scenario_entries:
            scenario = load_scenario(entry["path"])
            write_world_visualizations(scenario, Path(args.config_dir) / entry["name"])

    for method in args.methods:
        method_results: dict[str, dict] = {}
        with ProcessPoolExecutor(max_workers=args.jobs) as executor:
            futures = [executor.submit(_run_one, entry, method) for entry in scenario_entries]
            for future in as_completed(futures):
                name, metrics = future.result()
                method_results[name] = metrics
        results[method] = method_results

    aggregate = aggregate_results(results, manifest)
    winner = min(aggregate.items(), key=lambda item: item[1]["promoted_score"])[0]
    payload = {
        "manifest": str(manifest_path),
        "methods": args.methods,
        "results": results,
        "aggregate": aggregate,
        "winner": winner,
    }

    json_out = Path(args.json_out)
    json_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(json.dumps(payload, indent=2))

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
            "mean",
            round(metrics["holdout"]["avg_fused_mean_error_m"], 3),
        )


if __name__ == "__main__":
    main()
