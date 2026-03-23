from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

import numpy as np

from acoustic_array_sim.analysis import simulate_scenario, _estimate_position_ekf
from acoustic_array_sim.scenario import load_scenario


def summarize_single_node(state) -> dict:
    if len(state.nodes) != 1:
        raise ValueError("single_node_benchmark expects exactly one node")
    node = state.nodes[0]
    est_xyz = node.bearing_world_xyz
    true_xyz = node.true_bearing_world_xyz
    valid = np.linalg.norm(est_xyz, axis=1) > 1e-6
    if not np.any(valid):
        raise ValueError("No valid 3D bearing estimates produced")

    # RMS-based position estimate
    range_xyz = node.node_position_m[None, :] + est_xyz * node.estimated_range_m[:, None]
    source_err = np.linalg.norm(range_xyz - state.source_positions, axis=1)

    result = {
        "node_id": node.node_id,
        "mean_azimuth_error_deg": float(np.mean(node.bearing_error_deg[valid])),
        "median_azimuth_error_deg": float(np.median(node.bearing_error_deg[valid])),
        "mean_3d_angular_error_deg": float(np.mean(node.bearing_error_3d_deg[valid])),
        "median_3d_angular_error_deg": float(np.median(node.bearing_error_3d_deg[valid])),
        "p90_3d_angular_error_deg": float(np.percentile(node.bearing_error_3d_deg[valid], 90)),
        "mean_elevation_error_deg": float(np.mean(np.abs(node.bearing_elevation_deg[valid] - node.true_elevation_deg[valid]))),
        "median_elevation_error_deg": float(np.median(np.abs(node.bearing_elevation_deg[valid] - node.true_elevation_deg[valid]))),
        "mean_confidence": float(np.mean(node.bearing_confidence[valid])),
        "rms_position_mean_error_m": float(np.mean(source_err[valid])),
        "rms_position_median_error_m": float(np.median(source_err[valid])),
        "rms_position_p90_error_m": float(np.percentile(source_err[valid], 90)),
    }

    # EKF-based position estimate
    try:
        ekf_positions = _estimate_position_ekf(
            node.bearing_world_xyz,
            node.bearing_confidence,
            node.node_position_m,
            state.sample_rate_hz,
            node.estimated_range_m,
        )
        ekf_err = np.linalg.norm(ekf_positions - state.source_positions, axis=1)
        result["ekf_position_mean_error_m"] = float(np.mean(ekf_err[valid]))
        result["ekf_position_median_error_m"] = float(np.median(ekf_err[valid]))
        result["ekf_position_p90_error_m"] = float(np.percentile(ekf_err[valid], 90))
    except Exception as e:
        result["ekf_error"] = str(e)

    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "scenario",
        nargs="?",
        default=str(Path(__file__).resolve().parents[2] / "examples" / "single_node_spherical.json"),
    )
    parser.add_argument(
        "--methods",
        nargs="+",
        default=["harmonic_beamformer", "harmonic_beamformer_3d"],
    )
    args = parser.parse_args()

    scenario = load_scenario(args.scenario)
    results = {}
    for method in args.methods:
        scenario_copy = copy.deepcopy(scenario)
        scenario_copy.simulation.bearing_method = method
        state = simulate_scenario(scenario_copy)
        results[method] = summarize_single_node(state)

    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
