## Why

The acoustic array project needs a disciplined first implementation path. Right now the idea risks staying abstract: there is no bounded simulator, no canonical scenario format, and no repeatable way to generate synthetic sensor outputs for a moving source across multiple array nodes.

We are doing this now so the project starts with a narrow, testable research harness instead of expanding into vague "city-scale defense simulation" before the basic geometry and data pipeline are proven.

## What Changes

- Add a config-driven Python simulator for a bounded world, acoustic array nodes, and one moving source.
- Add a canonical scenario schema covering world bounds, node placement, microphone geometry, source signal, and trajectory.
- Add a first-pass propagation model that writes per-node multichannel WAV files and ground-truth metadata.
- Add a simple CLI entrypoint so scenarios can be run repeatedly and results written to structured output folders.

## Capabilities

### New Capabilities
- `scenario-schema`: Define the canonical JSON contract for the world, nodes, and source trajectory.
- `world-simulation`: Represent a bounded territory and sample source positions through time.
- `sensor-simulation`: Resolve per-microphone delays and attenuation for each node and export multichannel audio.
- `run-export`: Write structured outputs including copied scenario config, ground truth, node audio, and metadata.

### Modified Capabilities

None.

## Impact

- Introduces a new standalone Python repo at `/Users/harisrashid/repos/acoustic-array-sim`.
- Establishes OpenSpec artifacts for the first simulator milestone.
- Creates a baseline data pipeline that later DOA, classification, and fusion layers can consume without redesign.
