## Context

The project needs a first research harness that is simple enough to trust and extend. The user wants to define a territory, place multiple acoustic arrays at different positions, move a sound source along a trajectory, and export the resulting sensor data into files for later processing. The immediate goal is not realism at all costs. The immediate goal is to lock the scenario schema, world representation, and output format.

## Goals / Non-Goals

**Goals:**
- Define a canonical JSON scenario contract.
- Simulate a bounded world in Python.
- Support multiple acoustic array nodes with local microphone geometries.
- Support one moving source with a time-sampled trajectory.
- Export one multichannel WAV per node plus ground truth and metadata.

**Non-Goals:**
- Photorealistic terrain or city rendering.
- Full outdoor acoustic realism with reflection, diffraction, weather, and turbulence.
- Real-time DOA estimation, classification, or fusion.
- Multiple moving sources in the first version.

## Decisions

### The first world model is geometric, not cinematic

The world will be a bounded rectangle with optional terrain metadata and optional obstacle placeholders. The first runnable version can assume flat terrain while still reserving fields for height and future geometry.

Alternative considered:
- Start with a full 3D city or game-engine world.
Why not:
- That adds huge complexity before the simulator proves it can generate useful sensor outputs at all.

### The scenario contract is config-first

The simulator will take a JSON file describing:
- world dimensions
- sample rate and duration
- array node world positions
- microphone local coordinates within each node
- one source waveform definition
- one trajectory defined by timed waypoints

Alternative considered:
- Hard-code scenarios in Python.
Why not:
- That would make experiments harder to reproduce and compare.

### The first source signal is synthetic and deterministic

The first version will support a small set of synthetic source waveforms such as harmonic rotor-like tones and chirps. This keeps the simulator self-contained and predictable for testing.

Alternative considered:
- Require real recorded drone audio from day one.
Why not:
- That slows down early geometry and file-pipeline work. Real recordings can be introduced later as source assets.

### Propagation is first-pass only

The first version will model:
- finite speed of sound delay
- distance attenuation
- optional additive ambient noise

It will not model:
- reflection
- diffraction
- occlusion losses
- wind fields
- microphone frequency response

Alternative considered:
- Integrate complex room or outdoor propagation immediately.
Why not:
- That would blur whether failures are due to geometry, code, or physics assumptions.

### Node outputs are written independently

Each node gets its own folder with:
- multichannel raw WAV
- metadata

Global outputs include:
- copied scenario config
- ground truth CSV
- run summary

Alternative considered:
- Store everything in one binary bundle.
Why not:
- Simple file outputs are easier to inspect and debug.

## Risks / Trade-offs

- [The first simulator is too simplified] -> Accept this because the milestone is about data plumbing and geometry, not realism.
- [Heavy dependencies may fail to install on some machines] -> Keep the code path runnable even if advanced visualization or acoustics packages are not yet used deeply.
- [Synthetic signals can give false confidence] -> Make that limitation explicit in the README and OpenSpec artifacts.

## Migration Plan

1. Add OpenSpec artifacts and lock the v1 scenario contract.
2. Create the Python package scaffold and CLI.
3. Implement scenario parsing, trajectory sampling, and node-local microphone positioning.
4. Implement the first-pass audio generator and output writers.
5. Run one smoke-test scenario with multiple nodes and a moving source.

Rollback strategy:
- If advanced dependencies cause install friction, the core simulator can fall back to `numpy`, `scipy`, and `soundfile` only while keeping the same scenario schema.

## Open Questions

- Whether terrain should stay as metadata only in v1 or immediately affect source / node height.
- Whether ambient noise should be global, per-node, or both in the first scenario schema.
- Whether `pyroomacoustics` should be integrated directly in v1 generation or staged as a later implementation path once the base simulator is stable.
