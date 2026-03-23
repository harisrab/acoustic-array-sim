from __future__ import annotations

import numpy as np

from .models import TerrainConfig


def terrain_height(terrain: TerrainConfig, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    base = np.full_like(x, terrain.base_height_m, dtype=np.float64)
    if terrain.kind == "flat" or terrain.hill_center_m is None or terrain.hill_height_m == 0:
        return base
    cx, cy = terrain.hill_center_m
    dist_sq = (x - cx) ** 2 + (y - cy) ** 2
    hill = terrain.hill_height_m * np.exp(-dist_sq / (2.0 * terrain.hill_sigma_m**2))
    return base + hill
