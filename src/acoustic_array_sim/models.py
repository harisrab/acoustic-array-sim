from __future__ import annotations

from typing import List, Literal, Optional, Tuple

from pydantic import BaseModel, Field


Vec3 = Tuple[float, float, float]


class WorldConfig(BaseModel):
    name: str = "world"
    width_m: float = Field(gt=0)
    height_m: float = Field(gt=0)


class TerrainConfig(BaseModel):
    kind: Literal["flat", "hill"] = "flat"
    base_height_m: float = Field(default=0.0)
    hill_center_m: Optional[Tuple[float, float]] = None
    hill_height_m: float = Field(default=0.0)
    hill_sigma_m: float = Field(default=120.0, gt=0)


class SimulationConfig(BaseModel):
    duration_s: float = Field(gt=0)
    sample_rate_hz: int = Field(gt=0)
    speed_of_sound_m_s: float = Field(default=343.0, gt=0)
    noise_std: float = Field(default=0.0, ge=0.0)
    ambient_noise_profile: Literal["none", "quiet_urban", "traffic_heavy", "machinery_heavy", "windy"] = "none"
    ambient_noise_level: float = Field(default=1.0, ge=0.0)
    mic_gain_std_db: float = Field(default=0.75, ge=0.0)
    mic_phase_mismatch_deg: float = Field(default=6.0, ge=0.0)
    mic_time_offset_std_ms: float = Field(default=0.01, ge=0.0)
    node_clock_offset_std_ms: float = Field(default=0.15, ge=0.0)
    gcc_window_size: int = Field(default=1024, gt=32)
    gcc_hop_size: int = Field(default=128, gt=0)
    reflection_model: Literal["none", "point_echoes"] = "none"
    reflection_gain: float = Field(default=0.22, ge=0.0, le=1.0)
    doa_grid_step_deg: float = Field(default=5.0, gt=0.0, le=30.0)
    doa_max_harmonic_hz: float = Field(default=0.0, ge=0.0)
    bearing_method: Literal["gcc_phat", "srp_phat", "harmonic_beamformer", "harmonic_music", "harmonic_beamformer_3d", "srp_phat_3d"] = "harmonic_beamformer"
    fusion_method: Literal["robust_rays", "spatial_likelihood"] = "robust_rays"
    fusion_grid_resolution_m: float = Field(default=60.0, gt=1.0)
    fusion_bearing_sigma_deg: float = Field(default=18.0, gt=0.5)
    fusion_range_sigma_fraction: float = Field(default=0.35, gt=0.01, le=2.0)
    fusion_subset_k: int = Field(default=4, ge=0)
    fusion_min_angle_sep_deg: float = Field(default=10.0, ge=0.0, le=90.0)


class NodeConfig(BaseModel):
    id: str
    position_m: Vec3
    yaw_deg: float = 0.0
    microphones_m: List[Vec3]


class WorldObjectConfig(BaseModel):
    id: str
    type: Literal["box", "cylinder", "tower"]
    position_m: Vec3
    size_m: Vec3 = (20.0, 20.0, 20.0)
    radius_m: float = Field(default=8.0, gt=0)
    height_m: float = Field(default=20.0, gt=0)
    color: str = "#94a3b8"
    label: Optional[str] = None
    reflectivity: float = Field(default=0.5, ge=0.0, le=1.0)


class SignalConfig(BaseModel):
    kind: Literal["harmonic_tone", "drone_like"] = "harmonic_tone"
    fundamental_hz: float = Field(gt=0)
    harmonics: int = Field(default=4, ge=1)
    broadband_mix: float = Field(default=0.35, ge=0.0, le=1.0)
    band_center_hz: float = Field(default=900.0, gt=0)
    band_width_hz: float = Field(default=1400.0, gt=0)
    amplitude_mod_hz: float = Field(default=11.0, gt=0)
    amplitude_mod_depth: float = Field(default=0.22, ge=0.0, le=1.0)


class Waypoint(BaseModel):
    time_s: float = Field(ge=0)
    position_m: Vec3


class TrajectoryConfig(BaseModel):
    waypoints: List[Waypoint]


class SourceConfig(BaseModel):
    id: str
    signal: SignalConfig
    trajectory: TrajectoryConfig


class Scenario(BaseModel):
    benchmark_split: Optional[Literal["dev", "holdout", "density_sweep"]] = None
    benchmark_tags: List[str] = []
    world: WorldConfig
    terrain: TerrainConfig = TerrainConfig()
    simulation: SimulationConfig
    objects: List[WorldObjectConfig] = []
    nodes: List[NodeConfig]
    source: SourceConfig
