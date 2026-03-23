from __future__ import annotations

import argparse

from .scenario import load_scenario
from .simulator import run_scenario


def main() -> None:
    parser = argparse.ArgumentParser(description="Run an acoustic array simulation scenario.")
    parser.add_argument("scenario", help="Path to scenario JSON")
    parser.add_argument("--output-dir", default="output", help="Base directory for run output")
    args = parser.parse_args()

    scenario = load_scenario(args.scenario)
    result = run_scenario(scenario, args.output_dir)
    print(f"Wrote simulation output to {result.output_dir}")
    print(f"Generated nodes: {', '.join(result.node_ids)}")


if __name__ == "__main__":
    main()
