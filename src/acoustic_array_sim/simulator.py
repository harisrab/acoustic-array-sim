from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import json

import numpy as np
import pandas as pd
import soundfile as sf

from .analysis import resolve_microphone_world_positions, simulate_scenario
from .models import Scenario
from .visualizer import write_world_visualizations


@dataclass
class RunResult:
    output_dir: Path
    node_ids: list[str]

def run_scenario(scenario: Scenario, output_dir: str | Path) -> RunResult:
    output_path = Path(output_dir) / scenario.world.name
    output_path.mkdir(parents=True, exist_ok=True)

    state = simulate_scenario(scenario)
    sample_rate_hz = state.sample_rate_hz
    duration_s = state.duration_s
    source_positions = state.source_positions
    sample_count = len(state.timeline_s)

    ground_truth = pd.DataFrame(
        {
            "timestamp_s": state.timeline_s,
            "source_x_m": source_positions[:, 0],
            "source_y_m": source_positions[:, 1],
            "source_z_m": source_positions[:, 2],
        }
    )
    ground_truth.to_csv(output_path / "ground_truth.csv", index=False)
    (output_path / "scenario.json").write_text(scenario.model_dump_json(indent=2))

    node_ids: list[str] = []

    for node_state in state.nodes:
        node_ids.append(node_state.node_id)
        node_dir = output_path / node_state.node_id
        node_dir.mkdir(parents=True, exist_ok=True)
        sf.write(node_dir / "raw.wav", node_state.audio, sample_rate_hz)
        metadata = {
            "node_id": node_state.node_id,
            "node_position_m": node_state.node_position_m.tolist(),
            "microphone_world_positions_m": node_state.microphone_world_positions_m.tolist(),
            "sample_rate_hz": sample_rate_hz,
            "duration_s": duration_s,
        }
        (node_dir / "metadata.json").write_text(json.dumps(metadata, indent=2))

    summary = {
        "world": scenario.world.name,
        "duration_s": duration_s,
        "sample_rate_hz": sample_rate_hz,
        "node_ids": node_ids,
        "source_id": scenario.source.id,
    }
    (output_path / "summary.json").write_text(json.dumps(summary, indent=2))
    write_world_visualizations(scenario, output_path)
    return RunResult(output_dir=output_path, node_ids=node_ids)
