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


def _node_layout(node_count: int, layout: str) -> list[tuple[float, float]]:
    if layout == "equally_spaced_perimeter":
        seeds = [
            (450.0, 520.0),
            (2750.0, 580.0),
            (2620.0, 2660.0),
            (620.0, 2720.0),
            (1600.0, 430.0),
            (2870.0, 1600.0),
            (1600.0, 2860.0),
            (360.0, 1600.0),
        ]
    elif layout == "asymmetric_urban_scatter":
        seeds = [
            (520.0, 820.0),
            (1410.0, 520.0),
            (2460.0, 860.0),
            (2660.0, 1980.0),
            (1910.0, 2630.0),
            (1020.0, 2350.0),
            (620.0, 1710.0),
            (1520.0, 1490.0),
        ]
    elif layout == "corridor_biased":
        seeds = [
            (520.0, 640.0),
            (1050.0, 980.0),
            (1600.0, 1360.0),
            (2120.0, 1730.0),
            (2640.0, 2110.0),
            (870.0, 1940.0),
            (1460.0, 2460.0),
            (2320.0, 920.0),
        ]
    else:  # dense_core_sparse_edge
        seeds = [
            (900.0, 900.0),
            (1600.0, 980.0),
            (2210.0, 1180.0),
            (1120.0, 1780.0),
            (1780.0, 1860.0),
            (2460.0, 2100.0),
            (620.0, 2480.0),
            (2800.0, 660.0),
        ]
    return seeds[:node_count]


def _tower_heights(node_count: int, tower_height_m: float) -> list[float]:
    offsets = [0.0, 6.0, -4.0, 8.0, -2.0, 10.0, -6.0, 4.0]
    return [tower_height_m + offsets[i] for i in range(node_count)]


def _nodes(node_count: int, layout: str, tower_height_m: float) -> list[dict]:
    coords = _node_layout(node_count, layout)
    heights = _tower_heights(node_count, tower_height_m)
    yaw_base = {
        "equally_spaced_perimeter": 35.0,
        "asymmetric_urban_scatter": 65.0,
        "corridor_biased": 45.0,
        "dense_core_sparse_edge": 20.0,
    }[layout]
    nodes = []
    for idx, ((x, y), z) in enumerate(zip(coords, heights, strict=True), start=1):
        nodes.append(
            {
                "id": f"node_{idx:02d}",
                "position_m": [x, y, z],
                "yaw_deg": float((yaw_base + idx * 18.0) % 360.0),
                "microphones_m": MIC_CROSS,
            }
        )
    return nodes


def _trajectory(kind: str, altitude_m: float) -> list[dict]:
    if kind == "straight_diagonal":
        points = [(0.0, 160.0, 300.0), (4.0, 1580.0, 1610.0), (8.0, 3080.0, 2900.0)]
    elif kind == "straight_cross_range":
        points = [(0.0, 220.0, 1720.0), (4.0, 1600.0, 1640.0), (8.0, 3040.0, 1500.0)]
    elif kind == "close_pass":
        points = [(0.0, 260.0, 620.0), (2.5, 940.0, 1020.0), (5.5, 1720.0, 1540.0), (8.0, 2860.0, 2250.0)]
    elif kind == "curved_approach":
        points = [(0.0, 180.0, 420.0), (2.0, 860.0, 920.0), (4.0, 1400.0, 1640.0), (6.0, 2140.0, 2060.0), (8.0, 2840.0, 2320.0)]
    elif kind == "late_turn":
        points = [(0.0, 280.0, 3020.0), (3.0, 980.0, 2380.0), (5.5, 1760.0, 1910.0), (8.0, 2820.0, 920.0)]
    else:  # edge_ingress
        points = [(0.0, 3150.0, 460.0), (3.0, 2430.0, 860.0), (6.0, 1920.0, 1310.0), (8.0, 1570.0, 1750.0)]
    return [{"time_s": t, "position_m": [x, y, altitude_m + (0.8 * i)]} for i, (t, x, y) in enumerate(points)]


def _source_signal(profile: str) -> dict:
    if profile == "harmonic_drone_like":
        return {
            "kind": "drone_like",
            "fundamental_hz": 205.0,
            "harmonics": 6,
            "broadband_mix": 0.28,
            "band_center_hz": 1000.0,
            "band_width_hz": 1600.0,
            "amplitude_mod_hz": 12.0,
            "amplitude_mod_depth": 0.18,
        }
    if profile == "broadband_prop":
        return {
            "kind": "drone_like",
            "fundamental_hz": 220.0,
            "harmonics": 5,
            "broadband_mix": 0.45,
            "band_center_hz": 1200.0,
            "band_width_hz": 2200.0,
            "amplitude_mod_hz": 15.0,
            "amplitude_mod_depth": 0.16,
        }
    return {
        "kind": "harmonic_tone",
        "fundamental_hz": 195.0,
        "harmonics": 7,
        "broadband_mix": 0.0,
        "band_center_hz": 900.0,
        "band_width_hz": 1500.0,
        "amplitude_mod_hz": 10.0,
        "amplitude_mod_depth": 0.08,
    }


def _objects(reflection_regime: str) -> list[dict]:
    if reflection_regime == "none":
        return []
    if reflection_regime == "single_wall":
        return [
            {
                "id": "wall_01",
                "type": "box",
                "position_m": [1680.0, 1550.0, 30.0],
                "size_m": [220.0, 18.0, 60.0],
                "color": "#64748b",
                "reflectivity": 0.7,
            }
        ]
    if reflection_regime == "single_building":
        return [
            {
                "id": "building_01",
                "type": "box",
                "position_m": [1760.0, 1710.0, 42.0],
                "size_m": [110.0, 80.0, 84.0],
                "color": "#94a3b8",
                "reflectivity": 0.8,
            }
        ]
    if reflection_regime == "medium_urban_canyon":
        return [
            {"id": "building_01", "type": "box", "position_m": [1320.0, 1320.0, 38.0], "size_m": [120.0, 90.0, 76.0], "reflectivity": 0.75},
            {"id": "building_02", "type": "box", "position_m": [1820.0, 1430.0, 46.0], "size_m": [150.0, 95.0, 92.0], "reflectivity": 0.8},
            {"id": "tower_01", "type": "tower", "position_m": [2100.0, 1980.0, 28.0], "radius_m": 12.0, "height_m": 55.0, "reflectivity": 0.55},
        ]
    return [
        {"id": "building_01", "type": "box", "position_m": [980.0, 1220.0, 40.0], "size_m": [120.0, 90.0, 80.0], "reflectivity": 0.7},
        {"id": "building_02", "type": "box", "position_m": [1580.0, 1480.0, 44.0], "size_m": [160.0, 100.0, 88.0], "reflectivity": 0.8},
        {"id": "building_03", "type": "box", "position_m": [2170.0, 1860.0, 42.0], "size_m": [140.0, 120.0, 84.0], "reflectivity": 0.8},
        {"id": "building_04", "type": "box", "position_m": [1260.0, 2280.0, 38.0], "size_m": [110.0, 140.0, 76.0], "reflectivity": 0.7},
        {"id": "tower_01", "type": "tower", "position_m": [2460.0, 980.0, 30.0], "radius_m": 10.0, "height_m": 60.0, "reflectivity": 0.55},
        {"id": "cyl_01", "type": "cylinder", "position_m": [1920.0, 2440.0, 18.0], "radius_m": 18.0, "height_m": 36.0, "reflectivity": 0.45},
    ]


def _noise_config(profile: str) -> tuple[float, float]:
    return {
        "quiet_urban": (0.0015, 0.9),
        "traffic_heavy": (0.0022, 1.3),
        "machinery_heavy": (0.0020, 1.2),
        "windy": (0.0025, 1.4),
    }.get(profile, (0.0010, 0.0))


def _scenario(spec: dict) -> dict:
    noise_std, ambient_level = _noise_config(spec["ambient_noise_profile"])
    return {
        "benchmark_split": spec["split"],
        "benchmark_tags": [
            f"nodes:{spec['node_count']}",
            f"layout:{spec['layout']}",
            f"trajectory:{spec['trajectory']}",
            f"altitude:{int(spec['altitude_m'])}",
            f"source:{spec['source_profile']}",
            f"noise:{spec['ambient_noise_profile']}",
            f"reflection:{spec['reflection_regime']}",
        ],
        "world": {"name": spec["name"], "width_m": WORLD_W, "height_m": WORLD_H},
        "terrain": {"kind": "flat", "base_height_m": 0.0},
        "simulation": {
            "duration_s": 8.0,
            "sample_rate_hz": 16000,
            "speed_of_sound_m_s": 343.0,
            "noise_std": noise_std,
            "ambient_noise_profile": spec["ambient_noise_profile"],
            "ambient_noise_level": ambient_level,
            "mic_gain_std_db": spec["mic_gain_std_db"],
            "mic_phase_mismatch_deg": spec["mic_phase_mismatch_deg"],
            "mic_time_offset_std_ms": spec["mic_time_offset_std_ms"],
            "node_clock_offset_std_ms": spec["node_clock_offset_std_ms"],
            "gcc_window_size": 1024,
            "gcc_hop_size": 128,
            "reflection_model": "none" if spec["reflection_regime"] == "none" else "point_echoes",
            "reflection_gain": spec["reflection_gain"],
            "bearing_method": "harmonic_beamformer",
        },
        "objects": _objects(spec["reflection_regime"]),
        "nodes": _nodes(spec["node_count"], spec["layout"], spec["tower_height_m"]),
        "source": {
            "id": f"{spec['name']}_source",
            "signal": _source_signal(spec["source_profile"]),
            "trajectory": {"waypoints": _trajectory(spec["trajectory"], spec["altitude_m"])},
        },
    }


def _scenario_specs() -> list[dict]:
    mild_hw = {"mic_gain_std_db": 0.75, "mic_phase_mismatch_deg": 6.0, "mic_time_offset_std_ms": 0.01, "node_clock_offset_std_ms": 0.15, "reflection_gain": 0.18}
    harsh_hw = {"mic_gain_std_db": 1.25, "mic_phase_mismatch_deg": 9.0, "mic_time_offset_std_ms": 0.02, "node_clock_offset_std_ms": 0.3, "reflection_gain": 0.26}
    return [
        {"name": "dev_01_perimeter_diag_quiet", "split": "dev", "node_count": 3, "layout": "equally_spaced_perimeter", "tower_height_m": 35.0, "trajectory": "straight_diagonal", "altitude_m": 30.0, "source_profile": "harmonic_drone_like", "ambient_noise_profile": "quiet_urban", "reflection_regime": "none", **mild_hw},
        {"name": "dev_02_scatter_cross_traffic", "split": "dev", "node_count": 4, "layout": "asymmetric_urban_scatter", "tower_height_m": 35.0, "trajectory": "straight_cross_range", "altitude_m": 30.0, "source_profile": "broadband_prop", "ambient_noise_profile": "traffic_heavy", "reflection_regime": "single_wall", **mild_hw},
        {"name": "dev_03_corridor_close_building", "split": "dev", "node_count": 4, "layout": "corridor_biased", "tower_height_m": 50.0, "trajectory": "close_pass", "altitude_m": 25.0, "source_profile": "harmonic_drone_like", "ambient_noise_profile": "quiet_urban", "reflection_regime": "single_building", **mild_hw},
        {"name": "dev_04_dense_curve_machinery", "split": "dev", "node_count": 6, "layout": "dense_core_sparse_edge", "tower_height_m": 35.0, "trajectory": "curved_approach", "altitude_m": 35.0, "source_profile": "broadband_prop", "ambient_noise_profile": "machinery_heavy", "reflection_regime": "medium_urban_canyon", **mild_hw},
        {"name": "dev_05_scatter_late_turn_windy", "split": "dev", "node_count": 6, "layout": "asymmetric_urban_scatter", "tower_height_m": 50.0, "trajectory": "late_turn", "altitude_m": 50.0, "source_profile": "harmonic_drone_like", "ambient_noise_profile": "windy", "reflection_regime": "single_wall", **mild_hw},
        {"name": "dev_06_perimeter_edge_ingress_canyon", "split": "dev", "node_count": 6, "layout": "equally_spaced_perimeter", "tower_height_m": 35.0, "trajectory": "edge_ingress", "altitude_m": 30.0, "source_profile": "harmonic_drone_like", "ambient_noise_profile": "traffic_heavy", "reflection_regime": "medium_urban_canyon", **mild_hw},
        {"name": "dev_07_corridor_diag_dense_reflect", "split": "dev", "node_count": 8, "layout": "corridor_biased", "tower_height_m": 35.0, "trajectory": "straight_diagonal", "altitude_m": 30.0, "source_profile": "broadband_prop", "ambient_noise_profile": "machinery_heavy", "reflection_regime": "dense_reflective_clutter", **mild_hw},
        {"name": "dev_08_dense_cross_quiet", "split": "dev", "node_count": 8, "layout": "dense_core_sparse_edge", "tower_height_m": 20.0, "trajectory": "straight_cross_range", "altitude_m": 15.0, "source_profile": "harmonic_only", "ambient_noise_profile": "quiet_urban", "reflection_regime": "single_building", **mild_hw},
        {"name": "dev_09_scatter_curve_dense_reflect", "split": "dev", "node_count": 6, "layout": "asymmetric_urban_scatter", "tower_height_m": 35.0, "trajectory": "curved_approach", "altitude_m": 50.0, "source_profile": "harmonic_drone_like", "ambient_noise_profile": "traffic_heavy", "reflection_regime": "dense_reflective_clutter", **harsh_hw},
        {"name": "dev_10_perimeter_close_windy", "split": "dev", "node_count": 4, "layout": "equally_spaced_perimeter", "tower_height_m": 20.0, "trajectory": "close_pass", "altitude_m": 15.0, "source_profile": "broadband_prop", "ambient_noise_profile": "windy", "reflection_regime": "single_building", **harsh_hw},
        {"name": "dev_11_dense_late_turn_machinery", "split": "dev", "node_count": 8, "layout": "dense_core_sparse_edge", "tower_height_m": 50.0, "trajectory": "late_turn", "altitude_m": 35.0, "source_profile": "harmonic_drone_like", "ambient_noise_profile": "machinery_heavy", "reflection_regime": "medium_urban_canyon", **harsh_hw},
        {"name": "dev_12_corridor_edge_traffic", "split": "dev", "node_count": 6, "layout": "corridor_biased", "tower_height_m": 35.0, "trajectory": "edge_ingress", "altitude_m": 30.0, "source_profile": "harmonic_only", "ambient_noise_profile": "traffic_heavy", "reflection_regime": "single_wall", **harsh_hw},
        {"name": "holdout_01_scatter_diag_windy", "split": "holdout", "node_count": 4, "layout": "asymmetric_urban_scatter", "tower_height_m": 35.0, "trajectory": "straight_diagonal", "altitude_m": 30.0, "source_profile": "harmonic_drone_like", "ambient_noise_profile": "windy", "reflection_regime": "medium_urban_canyon", **mild_hw},
        {"name": "holdout_02_perimeter_curve_dense", "split": "holdout", "node_count": 6, "layout": "equally_spaced_perimeter", "tower_height_m": 50.0, "trajectory": "curved_approach", "altitude_m": 50.0, "source_profile": "broadband_prop", "ambient_noise_profile": "traffic_heavy", "reflection_regime": "dense_reflective_clutter", **harsh_hw},
        {"name": "holdout_03_dense_close_quiet", "split": "holdout", "node_count": 8, "layout": "dense_core_sparse_edge", "tower_height_m": 35.0, "trajectory": "close_pass", "altitude_m": 25.0, "source_profile": "harmonic_drone_like", "ambient_noise_profile": "quiet_urban", "reflection_regime": "single_building", **mild_hw},
        {"name": "holdout_04_corridor_cross_machinery", "split": "holdout", "node_count": 6, "layout": "corridor_biased", "tower_height_m": 20.0, "trajectory": "straight_cross_range", "altitude_m": 15.0, "source_profile": "harmonic_only", "ambient_noise_profile": "machinery_heavy", "reflection_regime": "single_wall", **harsh_hw},
        {"name": "holdout_05_scatter_late_turn_dense", "split": "holdout", "node_count": 8, "layout": "asymmetric_urban_scatter", "tower_height_m": 50.0, "trajectory": "late_turn", "altitude_m": 35.0, "source_profile": "broadband_prop", "ambient_noise_profile": "windy", "reflection_regime": "dense_reflective_clutter", **harsh_hw},
        {"name": "holdout_06_perimeter_edge_quiet", "split": "holdout", "node_count": 3, "layout": "equally_spaced_perimeter", "tower_height_m": 35.0, "trajectory": "edge_ingress", "altitude_m": 30.0, "source_profile": "harmonic_drone_like", "ambient_noise_profile": "quiet_urban", "reflection_regime": "none", **mild_hw},
    ]


def main() -> None:
    root = Path(__file__).resolve().parents[2] / "examples" / "city_benchmark"
    root.mkdir(parents=True, exist_ok=True)
    manifest = {"generated_at": "2026-03-23", "world_assumption": "urban cell towers spaced across ~2 mile square city sector", "scenarios": []}
    for spec in _scenario_specs():
        scenario = _scenario(spec)
        path = root / f"{spec['name']}.json"
        path.write_text(json.dumps(scenario, indent=2))
        manifest["scenarios"].append(
            {
                "name": spec["name"],
                "path": str(path),
                "split": spec["split"],
                "node_count": spec["node_count"],
                "layout": spec["layout"],
                "trajectory": spec["trajectory"],
                "altitude_m": spec["altitude_m"],
                "source_profile": spec["source_profile"],
                "ambient_noise_profile": spec["ambient_noise_profile"],
                "reflection_regime": spec["reflection_regime"],
            }
        )
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"Wrote {len(manifest['scenarios'])} city benchmark scenarios to {root}")


if __name__ == "__main__":
    main()
