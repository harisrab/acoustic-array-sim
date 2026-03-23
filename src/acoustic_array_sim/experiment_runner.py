from __future__ import annotations

import argparse
import copy
from pathlib import Path

import numpy as np

from acoustic_array_sim.analysis import simulate_scenario
from acoustic_array_sim.scenario import load_scenario


def summarize_method(state) -> str:
    lines: list[str] = []
    valid = ~np.isnan(state.fused_estimate_xyz[:, 0])
    valid_err = state.fused_estimate_error_m[valid]
    lines.append(f"- fused valid ratio: {float(np.mean(valid)):.4f}")
    lines.append(f"- fused mean error (m): {float(np.mean(valid_err)):.3f}")
    lines.append(f"- fused median error (m): {float(np.median(valid_err)):.3f}")
    lines.append(f"- fused p90 error (m): {float(np.percentile(valid_err, 90)):.3f}")
    lines.append(f"- fused max error (m): {float(np.max(valid_err)):.3f}")
    for node in state.nodes:
        lines.append(
            f"- {node.node_id}: mean bearing err {float(np.mean(node.bearing_error_deg)):.3f} deg, "
            f"median {float(np.median(node.bearing_error_deg)):.3f} deg, "
            f"mean conf {float(np.mean(node.bearing_confidence)):.3f}"
        )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("scenario", nargs="?", default=str(Path(__file__).resolve().parents[2] / "examples" / "basic_scenario.json"))
    parser.add_argument("--methods", nargs="+", default=["gcc_phat", "srp_phat", "harmonic_beamformer"])
    args = parser.parse_args()

    scenario = load_scenario(args.scenario)
    for method in args.methods:
        scenario_copy = copy.deepcopy(scenario)
        scenario_copy.simulation.bearing_method = method
        state = simulate_scenario(scenario_copy)
        print(f"## {method}")
        print(summarize_method(state))
        print()


if __name__ == "__main__":
    main()
