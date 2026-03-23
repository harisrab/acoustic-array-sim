from __future__ import annotations

import json
from pathlib import Path


WORLD_W = 3200.0
WORLD_H = 3200.0
MIC_CROSS = [
    [0.18, 0.0, 0.0],
    [0.0, 0.18, 0.0],
    [-0.18, 0.0, 0.0],
    [0.0, -0.18, 0.0],
]


def _perimeter_nodes(node_count: int) -> list[dict]:
    center_x = WORLD_W / 2.0
    center_y = WORLD_H / 2.0
    radius = 1180.0
    import math

    nodes: list[dict] = []
    for idx in range(node_count):
        theta = 2.0 * math.pi * idx / node_count
        x = center_x + radius * math.cos(theta)
        y = center_y + radius * math.sin(theta)
        yaw_deg = (math.degrees(theta) + 180.0) % 360.0
        z = 38.0 + (4.0 if idx % 2 == 0 else -2.0)
        nodes.append(
            {
                "id": f"node_{idx + 1:02d}",
                "position_m": [round(x, 2), round(y, 2), z],
                "yaw_deg": round(yaw_deg, 2),
                "microphones_m": MIC_CROSS,
            }
        )
    return nodes


def _objects() -> list[dict]:
    return [
        {"id": "building_01", "type": "box", "position_m": [1320.0, 1420.0, 38.0], "size_m": [120.0, 100.0, 76.0], "reflectivity": 0.75, "color": "#64748b"},
        {"id": "building_02", "type": "box", "position_m": [1880.0, 1580.0, 44.0], "size_m": [145.0, 95.0, 88.0], "reflectivity": 0.82, "color": "#94a3b8"},
        {"id": "building_03", "type": "box", "position_m": [2280.0, 2120.0, 42.0], "size_m": [130.0, 110.0, 84.0], "reflectivity": 0.78, "color": "#64748b"},
        {"id": "tower_01", "type": "tower", "position_m": [980.0, 2260.0, 28.0], "radius_m": 11.0, "height_m": 56.0, "reflectivity": 0.55, "color": "#475569"},
    ]


def _scenario(node_count: int) -> dict:
    return {
        "benchmark_split": "density_sweep",
        "benchmark_tags": [
            f"nodes:{node_count}",
            "layout:balanced_perimeter",
            "trajectory:controlled_curve",
            "altitude:35",
            "source:harmonic_drone_like",
            "noise:traffic_heavy",
            "reflection:medium_urban_canyon",
        ],
        "world": {"name": f"density_sweep_{node_count:02d}_nodes", "width_m": WORLD_W, "height_m": WORLD_H},
        "terrain": {"kind": "flat", "base_height_m": 0.0},
        "simulation": {
            "duration_s": 8.0,
            "sample_rate_hz": 16000,
            "speed_of_sound_m_s": 343.0,
            "noise_std": 0.0022,
            "ambient_noise_profile": "traffic_heavy",
            "ambient_noise_level": 1.25,
            "mic_gain_std_db": 0.75,
            "mic_phase_mismatch_deg": 6.0,
            "mic_time_offset_std_ms": 0.01,
            "node_clock_offset_std_ms": 0.15,
            "gcc_window_size": 1024,
            "gcc_hop_size": 128,
            "reflection_model": "point_echoes",
            "reflection_gain": 0.20,
            "bearing_method": "harmonic_beamformer",
        },
        "objects": _objects(),
        "nodes": _perimeter_nodes(node_count),
        "source": {
            "id": f"density_sweep_source_{node_count}",
            "signal": {
                "kind": "drone_like",
                "fundamental_hz": 210.0,
                "harmonics": 6,
                "broadband_mix": 0.30,
                "band_center_hz": 1050.0,
                "band_width_hz": 1700.0,
                "amplitude_mod_hz": 13.0,
                "amplitude_mod_depth": 0.18,
            },
            "trajectory": {
                "waypoints": [
                    {"time_s": 0.0, "position_m": [260.0, 480.0, 35.0]},
                    {"time_s": 2.0, "position_m": [980.0, 1040.0, 36.0]},
                    {"time_s": 4.0, "position_m": [1580.0, 1640.0, 37.0]},
                    {"time_s": 6.0, "position_m": [2220.0, 2060.0, 38.0]},
                    {"time_s": 8.0, "position_m": [2920.0, 2480.0, 39.0]},
                ]
            },
        },
    }


def main() -> None:
    root = Path(__file__).resolve().parents[2] / "examples" / "density_sweep"
    root.mkdir(parents=True, exist_ok=True)
    counts = [3, 4, 6, 8, 10, 15]
    manifest = {"generated_at": "2026-03-23", "counts": counts, "scenarios": []}
    for count in counts:
        scenario = _scenario(count)
        path = root / f"density_sweep_{count:02d}_nodes.json"
        path.write_text(json.dumps(scenario, indent=2))
        manifest["scenarios"].append({"name": scenario["world"]["name"], "path": str(path), "node_count": count})
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"Wrote density sweep scenarios to {root}")


if __name__ == "__main__":
    main()
