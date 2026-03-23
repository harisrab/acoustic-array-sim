from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np

from .analysis import resolve_microphone_world_positions
from .models import Scenario
from .trajectory import sample_trajectory


def _downsample_positions(positions: np.ndarray, max_points: int = 4000) -> np.ndarray:
    if len(positions) <= max_points:
        return positions
    step = max(1, len(positions) // max_points)
    return positions[::step]


def _style_axes(ax: plt.Axes, scenario: Scenario) -> None:
    ax.set_xlim(0, scenario.world.width_m)
    ax.set_ylim(0, scenario.world.height_m)
    ax.set_xlabel("X (m)")
    ax.set_ylabel("Y (m)")
    ax.grid(True, alpha=0.25)


def write_world_visualizations(scenario: Scenario, output_dir: str | Path) -> None:
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    source_positions = sample_trajectory(
        scenario.source.trajectory,
        scenario.simulation.sample_rate_hz,
        scenario.simulation.duration_s,
    )
    source_positions = _downsample_positions(source_positions)

    fig, ax = plt.subplots(figsize=(10, 10))
    ax.set_title(f"{scenario.world.name} — Top Down")
    _style_axes(ax, scenario)
    ax.plot(source_positions[:, 0], source_positions[:, 1], color="#f97316", linewidth=2.5, label="source path")
    ax.scatter(source_positions[0, 0], source_positions[0, 1], color="#22c55e", s=90, label="start")
    ax.scatter(source_positions[-1, 0], source_positions[-1, 1], color="#ef4444", s=90, label="end")

    for obj in scenario.objects:
        pos = np.asarray(obj.position_m, dtype=np.float64)
        if obj.type == "box":
            size = np.asarray(obj.size_m[:2], dtype=np.float64)
            rect = plt.Rectangle((pos[0] - size[0] / 2, pos[1] - size[1] / 2), size[0], size[1], color=obj.color, alpha=0.25)
            ax.add_patch(rect)
        else:
            radius = obj.radius_m
            circ = plt.Circle((pos[0], pos[1]), radius, color=obj.color, alpha=0.25)
            ax.add_patch(circ)

    for node in scenario.nodes:
        node_pos = np.asarray(node.position_m, dtype=np.float64)
        mic_positions = resolve_microphone_world_positions(node)
        ax.scatter(node_pos[0], node_pos[1], color="#2563eb", s=120, marker="^")
        ax.scatter(mic_positions[:, 0], mic_positions[:, 1], color="#7c3aed", s=28)
        ax.text(node_pos[0] + 10, node_pos[1] + 10, node.id, fontsize=10)
        ax.plot(mic_positions[[0, 2], 0], mic_positions[[0, 2], 1], color="#ef4444", linewidth=1.2, alpha=0.8)
        ax.plot(mic_positions[[1, 3], 0], mic_positions[[1, 3], 1], color="#22c55e", linewidth=1.2, alpha=0.8)
        yaw_rad = np.deg2rad(node.yaw_deg)
        ax.arrow(
            node_pos[0],
            node_pos[1],
            45.0 * np.cos(yaw_rad),
            45.0 * np.sin(yaw_rad),
            color="#facc15",
            width=3.0,
            head_width=30.0,
            alpha=0.7,
            length_includes_head=True,
        )

    ax.legend(loc="upper right")
    fig.tight_layout()
    fig.savefig(output_path / "world_top_down.png", dpi=180)
    plt.close(fig)

    fig = plt.figure(figsize=(12, 9))
    ax3d = fig.add_subplot(111, projection="3d")
    ax3d.set_title(f"{scenario.world.name} — Isometric")
    ax3d.set_xlim(0, scenario.world.width_m)
    ax3d.set_ylim(0, scenario.world.height_m)
    ax3d.set_zlim(0, max(60.0, np.max(source_positions[:, 2]) + 25.0))
    ax3d.set_xlabel("X (m)")
    ax3d.set_ylabel("Y (m)")
    ax3d.set_zlabel("Z (m)")
    ax3d.plot(source_positions[:, 0], source_positions[:, 1], source_positions[:, 2], color="#f97316", linewidth=2.2)
    ax3d.scatter(source_positions[0, 0], source_positions[0, 1], source_positions[0, 2], color="#22c55e", s=60)
    ax3d.scatter(source_positions[-1, 0], source_positions[-1, 1], source_positions[-1, 2], color="#ef4444", s=60)

    for node in scenario.nodes:
        node_pos = np.asarray(node.position_m, dtype=np.float64)
        mic_positions = resolve_microphone_world_positions(node)
        ax3d.plot([node_pos[0], node_pos[0]], [node_pos[1], node_pos[1]], [0.0, node_pos[2]], color="#334155", linewidth=2.0)
        ax3d.scatter(node_pos[0], node_pos[1], node_pos[2], color="#2563eb", s=70, marker="^")
        ax3d.scatter(mic_positions[:, 0], mic_positions[:, 1], mic_positions[:, 2], color="#7c3aed", s=18)
        ax3d.plot(mic_positions[[0, 2], 0], mic_positions[[0, 2], 1], mic_positions[[0, 2], 2], color="#ef4444", linewidth=1.4, alpha=0.85)
        ax3d.plot(mic_positions[[1, 3], 0], mic_positions[[1, 3], 1], mic_positions[[1, 3], 2], color="#22c55e", linewidth=1.4, alpha=0.85)
        ax3d.text(node_pos[0] + 8, node_pos[1] + 8, node_pos[2] + 3, node.id, fontsize=9)

    for obj in scenario.objects:
        pos = np.asarray(obj.position_m, dtype=np.float64)
        ax3d.scatter(pos[0], pos[1], pos[2], color=obj.color, s=80, alpha=0.55)

    ax3d.view_init(elev=28, azim=-58)
    fig.tight_layout()
    fig.savefig(output_path / "world_isometric.png", dpi=180)
    plt.close(fig)
