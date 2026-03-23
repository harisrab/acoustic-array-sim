from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np


def _extract_tag_value(tags: list[str], prefix: str) -> str | None:
    for tag in tags:
        if tag.startswith(prefix):
            return tag.split(":", 1)[1]
    return None


def _aggregate(items: list[dict]) -> dict:
    return {
        "count": len(items),
        "avg_score": float(np.mean([x["score"] for x in items])),
        "avg_fused_mean_error_m": float(np.mean([x["fused_mean_error_m"] for x in items])),
        "avg_fused_median_error_m": float(np.mean([x["fused_median_error_m"] for x in items])),
        "avg_fused_p90_error_m": float(np.mean([x["fused_p90_error_m"] for x in items])),
        "avg_track_jitter_m_per_step": float(np.mean([x["track_jitter_m_per_step"] for x in items])),
        "avg_false_confidence_rate": float(np.mean([x["false_confidence_rate"] for x in items])),
        "avg_dropout_rate": float(np.mean([x["dropout_rate"] for x in items])),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("results_json")
    parser.add_argument("--method", default="harmonic_beamformer")
    parser.add_argument("--json-out", default="")
    args = parser.parse_args()

    payload = json.loads(Path(args.results_json).read_text())
    method_results: dict[str, dict] = payload["results"][args.method]

    by_split_node_count: dict[str, dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))
    by_split_layout: dict[str, dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))
    by_split_reflection: dict[str, dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))

    for scenario_name, metrics in method_results.items():
        split = metrics["split"]
        tags = metrics["tags"]
        node_count = _extract_tag_value(tags, "nodes:") or "unknown"
        layout = _extract_tag_value(tags, "layout:") or "unknown"
        reflection = _extract_tag_value(tags, "reflection:") or "unknown"
        by_split_node_count[split][node_count].append(metrics)
        by_split_layout[split][layout].append(metrics)
        by_split_reflection[split][reflection].append(metrics)

    summary = {
        "method": args.method,
        "by_split_node_count": {
            split: {key: _aggregate(values) for key, values in sorted(groups.items(), key=lambda item: int(item[0]) if item[0].isdigit() else 999)}
            for split, groups in by_split_node_count.items()
        },
        "by_split_layout": {
            split: {key: _aggregate(values) for key, values in sorted(groups.items())}
            for split, groups in by_split_layout.items()
        },
        "by_split_reflection": {
            split: {key: _aggregate(values) for key, values in sorted(groups.items())}
            for split, groups in by_split_reflection.items()
        },
    }

    if args.json_out:
        Path(args.json_out).write_text(json.dumps(summary, indent=2))

    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
