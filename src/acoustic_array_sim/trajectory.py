from __future__ import annotations

import numpy as np

from .models import TrajectoryConfig


def sample_trajectory(config: TrajectoryConfig, sample_rate_hz: int, duration_s: float) -> np.ndarray:
    sample_count = int(sample_rate_hz * duration_s)
    t = np.arange(sample_count, dtype=np.float64) / sample_rate_hz

    waypoints = sorted(config.waypoints, key=lambda w: w.time_s)
    waypoint_times = np.array([w.time_s for w in waypoints], dtype=np.float64)
    waypoint_positions = np.array([w.position_m for w in waypoints], dtype=np.float64)

    positions = np.empty((sample_count, 3), dtype=np.float64)
    for axis in range(3):
        positions[:, axis] = np.interp(
            t,
            waypoint_times,
            waypoint_positions[:, axis],
            left=waypoint_positions[0, axis],
            right=waypoint_positions[-1, axis],
        )
    return positions
