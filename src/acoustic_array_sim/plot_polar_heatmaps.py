"""Generate polar heatmap plots of DOA error vs source position."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
from matplotlib.cm import ScalarMappable
from scipy.interpolate import griddata

from acoustic_array_sim.analysis import simulate_scenario, _estimate_position_ekf
from acoustic_array_sim.scenario import load_scenario


def run_and_extract(scenario_path: str, method: str = "harmonic_beamformer_3d"):
    """Run simulation and extract per-frame data."""
    scenario = load_scenario(scenario_path)
    scenario.simulation.bearing_method = method
    state = simulate_scenario(scenario)
    node = state.nodes[0]

    # Source position relative to node
    node_pos = node.node_position_m
    rel = state.source_positions - node_pos[None, :]

    # True azimuth and elevation from node
    horiz = np.linalg.norm(rel[:, :2], axis=1)
    true_az_deg = np.rad2deg(np.arctan2(rel[:, 1], rel[:, 0]))
    true_el_deg = np.rad2deg(np.arctan2(rel[:, 2], np.maximum(horiz, 1e-9)))
    true_range_m = np.linalg.norm(rel, axis=1)

    # Errors
    error_3d_deg = node.bearing_error_3d_deg
    error_az_deg = node.bearing_error_deg
    error_el_deg = np.abs(node.bearing_elevation_deg - node.true_elevation_deg)
    confidence = node.bearing_confidence

    # Estimated bearing
    est_xyz = node.bearing_world_xyz
    est_horiz = np.linalg.norm(est_xyz[:, :2], axis=1)
    est_az_deg = np.rad2deg(np.arctan2(est_xyz[:, 1], est_xyz[:, 0]))
    est_el_deg = np.rad2deg(np.arctan2(est_xyz[:, 2], np.maximum(est_horiz, 1e-9)))

    # Subsample to ~100 points for cleaner plots
    step = max(1, len(true_az_deg) // 500)
    idx = np.arange(0, len(true_az_deg), step)

    return {
        "true_az_deg": true_az_deg[idx],
        "true_el_deg": true_el_deg[idx],
        "true_range_m": true_range_m[idx],
        "est_az_deg": est_az_deg[idx],
        "est_el_deg": est_el_deg[idx],
        "error_3d_deg": error_3d_deg[idx],
        "error_az_deg": error_az_deg[idx],
        "error_el_deg": error_el_deg[idx],
        "confidence": confidence[idx],
        "timeline_s": state.timeline_s[idx],
    }


def plot_polar_error_heatmap(data: dict, title: str, output_path: str):
    """Create a multi-panel figure with polar heatmaps."""
    fig = plt.figure(figsize=(22, 18), facecolor="white")
    fig.suptitle(title, fontsize=16, fontweight="bold", y=0.98)

    az_rad = np.deg2rad(data["true_az_deg"])
    el_deg = data["true_el_deg"]
    # For polar plots: r = 90 - elevation (so overhead = center, horizon = edge)
    r = 90.0 - el_deg

    error_3d = data["error_3d_deg"]
    error_az = data["error_az_deg"]
    error_el = data["error_el_deg"]
    conf = data["confidence"]

    # ---- Panel 1: 3D Angular Error polar scatter ----
    ax1 = fig.add_subplot(2, 3, 1, polar=True)
    ax1.set_theta_zero_location("E")
    ax1.set_theta_direction(1)
    sc1 = ax1.scatter(az_rad, r, c=error_3d, cmap="hot_r", s=12, alpha=0.8,
                       vmin=0, vmax=min(np.percentile(error_3d, 95), 30))
    ax1.set_title("3D Angular Error (°)", fontsize=12, pad=15)
    ax1.set_rmax(95)
    ax1.set_rticks([0, 15, 30, 45, 60, 75, 90])
    ax1.set_yticklabels(["90°", "75°", "60°", "45°", "30°", "15°", "0°"], fontsize=7)
    cb1 = plt.colorbar(sc1, ax=ax1, pad=0.12, shrink=0.8)
    cb1.set_label("Error (°)", fontsize=9)

    # ---- Panel 2: Azimuth Error polar scatter ----
    ax2 = fig.add_subplot(2, 3, 2, polar=True)
    ax2.set_theta_zero_location("E")
    ax2.set_theta_direction(1)
    sc2 = ax2.scatter(az_rad, r, c=error_az, cmap="hot_r", s=12, alpha=0.8,
                       vmin=0, vmax=min(np.percentile(error_az, 95), 30))
    ax2.set_title("Azimuth Error (°)", fontsize=12, pad=15)
    ax2.set_rmax(95)
    ax2.set_rticks([0, 15, 30, 45, 60, 75, 90])
    ax2.set_yticklabels(["90°", "75°", "60°", "45°", "30°", "15°", "0°"], fontsize=7)
    cb2 = plt.colorbar(sc2, ax=ax2, pad=0.12, shrink=0.8)
    cb2.set_label("Error (°)", fontsize=9)

    # ---- Panel 3: Elevation Error polar scatter ----
    ax3 = fig.add_subplot(2, 3, 3, polar=True)
    ax3.set_theta_zero_location("E")
    ax3.set_theta_direction(1)
    sc3 = ax3.scatter(az_rad, r, c=error_el, cmap="hot_r", s=12, alpha=0.8,
                       vmin=0, vmax=min(np.percentile(error_el, 95), 30))
    ax3.set_title("Elevation Error (°)", fontsize=12, pad=15)
    ax3.set_rmax(95)
    ax3.set_rticks([0, 15, 30, 45, 60, 75, 90])
    ax3.set_yticklabels(["90°", "75°", "60°", "45°", "30°", "15°", "0°"], fontsize=7)
    cb3 = plt.colorbar(sc3, ax=ax3, pad=0.12, shrink=0.8)
    cb3.set_label("Error (°)", fontsize=9)

    # ---- Panel 4: Confidence polar scatter ----
    ax4 = fig.add_subplot(2, 3, 4, polar=True)
    ax4.set_theta_zero_location("E")
    ax4.set_theta_direction(1)
    sc4 = ax4.scatter(az_rad, r, c=conf, cmap="RdYlGn", s=12, alpha=0.8,
                       vmin=0, vmax=1)
    ax4.set_title("Confidence", fontsize=12, pad=15)
    ax4.set_rmax(95)
    ax4.set_rticks([0, 15, 30, 45, 60, 75, 90])
    ax4.set_yticklabels(["90°", "75°", "60°", "45°", "30°", "15°", "0°"], fontsize=7)
    cb4 = plt.colorbar(sc4, ax=ax4, pad=0.12, shrink=0.8)
    cb4.set_label("Confidence", fontsize=9)

    # ---- Panel 5: True vs Estimated bearing (azimuth) ----
    ax5 = fig.add_subplot(2, 3, 5)
    t = data["timeline_s"]
    ax5.plot(t, data["true_az_deg"], "b-", linewidth=1.5, label="True azimuth", alpha=0.8)
    ax5.plot(t, data["est_az_deg"], "r--", linewidth=1.0, label="Estimated azimuth", alpha=0.7)
    ax5.set_xlabel("Time (s)", fontsize=10)
    ax5.set_ylabel("Azimuth (°)", fontsize=10)
    ax5.set_title("Azimuth Tracking", fontsize=12)
    ax5.legend(fontsize=9)
    ax5.grid(True, alpha=0.3)

    # ---- Panel 6: True vs Estimated bearing (elevation) ----
    ax6 = fig.add_subplot(2, 3, 6)
    ax6.plot(t, data["true_el_deg"], "b-", linewidth=1.5, label="True elevation", alpha=0.8)
    ax6.plot(t, data["est_el_deg"], "r--", linewidth=1.0, label="Estimated elevation", alpha=0.7)
    ax6.set_xlabel("Time (s)", fontsize=10)
    ax6.set_ylabel("Elevation (°)", fontsize=10)
    ax6.set_title("Elevation Tracking", fontsize=12)
    ax6.legend(fontsize=9)
    ax6.grid(True, alpha=0.3)

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    plt.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"Saved: {output_path}")


def plot_trajectory_3d(data: dict, node_pos: list, title: str, output_path: str):
    """Create a 3D trajectory plot with error coloring."""
    fig = plt.figure(figsize=(12, 10), facecolor="white")
    ax = fig.add_subplot(111, projection="3d")

    # True trajectory
    rel_x = data["true_az_deg"]  # reuse for direction, but plot actual positions
    # Reconstruct positions from az, el, range
    az_rad = np.deg2rad(data["true_az_deg"])
    el_rad = np.deg2rad(data["true_el_deg"])
    rng = data["true_range_m"]
    x = node_pos[0] + rng * np.cos(el_rad) * np.cos(az_rad)
    y = node_pos[1] + rng * np.cos(el_rad) * np.sin(az_rad)
    z = node_pos[2] + rng * np.sin(el_rad)

    # Error coloring
    err = data["error_3d_deg"]
    vmax = min(np.percentile(err, 95), 30)

    sc = ax.scatter(x, y, z, c=err, cmap="hot_r", s=8, alpha=0.7, vmin=0, vmax=vmax)
    ax.plot(x, y, z, "k-", alpha=0.15, linewidth=0.5)

    # Node position
    ax.scatter(*node_pos, c="blue", s=200, marker="^", zorder=5, label="Node")

    ax.set_xlabel("X (m)")
    ax.set_ylabel("Y (m)")
    ax.set_zlabel("Z (m)")
    ax.set_title(title, fontsize=13, fontweight="bold")
    ax.legend(fontsize=10)

    cb = plt.colorbar(sc, ax=ax, pad=0.1, shrink=0.6)
    cb.set_label("3D Angular Error (°)")

    plt.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"Saved: {output_path}")


def main():
    output_dir = Path("/sessions/funny-dreamy-dijkstra/mnt/acoustic-array-sim/output/plots")
    output_dir.mkdir(parents=True, exist_ok=True)

    scenarios = [
        ("examples/single_node_grid2.json", "Standard Trajectory (2° grid)", "standard"),
        ("examples/single_node_azimuth_circle.json", "Azimuth Circle (360° sweep)", "azimuth_circle"),
        ("examples/single_node_elevation_sweep.json", "Elevation Sweep (3°→85°)", "elevation_sweep"),
    ]

    methods = ["harmonic_beamformer_3d", "srp_phat_3d"]

    for scenario_path, scenario_name, tag in scenarios:
        print(f"\n{'='*60}")
        print(f"Processing: {scenario_name}")
        print(f"{'='*60}")

        scenario = load_scenario(scenario_path)
        node_pos = list(scenario.nodes[0].position_m)

        for method in methods:
            method_label = "Harmonic BF 3D" if "harmonic" in method else "SRP-PHAT 3D"
            print(f"\n  Method: {method_label}")

            data = run_and_extract(scenario_path, method)

            # Summary stats
            print(f"    Mean 3D error:    {np.mean(data['error_3d_deg']):.2f}°")
            print(f"    Median 3D error:  {np.median(data['error_3d_deg']):.2f}°")
            print(f"    Mean confidence:  {np.mean(data['confidence']):.3f}")

            # Polar heatmap
            plot_polar_error_heatmap(
                data,
                f"{scenario_name}\nMethod: {method_label}",
                str(output_dir / f"polar_{tag}_{method}.png"),
            )

            # 3D trajectory
            plot_trajectory_3d(
                data, node_pos,
                f"{scenario_name} — {method_label}",
                str(output_dir / f"trajectory_3d_{tag}_{method}.png"),
            )

    # ---- Comparison summary plot ----
    print(f"\n{'='*60}")
    print("Generating comparison summary...")
    print(f"{'='*60}")

    fig, axes = plt.subplots(2, 3, figsize=(20, 12), facecolor="white")
    fig.suptitle("Single-Node DOA Performance Comparison", fontsize=16, fontweight="bold")

    for col, (scenario_path, scenario_name, tag) in enumerate(scenarios):
        for row, method in enumerate(methods):
            data = run_and_extract(scenario_path, method)
            method_label = "Harmonic BF 3D" if "harmonic" in method else "SRP-PHAT 3D"

            ax = axes[row, col]
            t = data["timeline_s"]

            ax.fill_between(t, 0, data["error_3d_deg"], alpha=0.3, color="red")
            ax.plot(t, data["error_3d_deg"], "r-", linewidth=0.8, label="3D error")
            ax.plot(t, data["error_az_deg"], "b-", linewidth=0.8, alpha=0.6, label="Az error")
            ax.plot(t, data["error_el_deg"], "g-", linewidth=0.8, alpha=0.6, label="El error")

            mean_err = np.mean(data["error_3d_deg"])
            med_err = np.median(data["error_3d_deg"])
            ax.axhline(mean_err, color="red", linestyle="--", alpha=0.5, linewidth=1)

            ax.set_title(f"{scenario_name}\n{method_label} (mean={mean_err:.1f}°, med={med_err:.1f}°)",
                        fontsize=10)
            ax.set_xlabel("Time (s)", fontsize=9)
            ax.set_ylabel("Error (°)", fontsize=9)
            ax.set_ylim(0, min(max(data["error_3d_deg"]) * 1.2, 60))
            ax.legend(fontsize=7, loc="upper right")
            ax.grid(True, alpha=0.3)

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    summary_path = str(output_dir / "comparison_summary.png")
    plt.savefig(summary_path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"Saved: {summary_path}")


if __name__ == "__main__":
    main()
