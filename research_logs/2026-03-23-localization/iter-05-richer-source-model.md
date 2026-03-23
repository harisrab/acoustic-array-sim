# Iteration 05 — Richer Drone-Like Source Model

## Technique

Extended the source from a pure harmonic stack to a richer drone-like signal:

- harmonic tonal stack
- broadband band-limited component
- slow amplitude modulation to imitate rotor-envelope variation

The goal was to test whether GCC/SRP methods were underperforming mainly because the previous source was too narrowband.

## Artifact Saved

A sample WAV was exported for inspection:

- `/Users/harisrashid/repos/acoustic-array-sim/output/samples/drone_like_source.wav`

## Results

### `gcc_phat`

- fused mean error: `569.114 m`
- fused median error: `507.781 m`

### `srp_phat`

- fused mean error: `501.974 m`
- fused median error: `454.030 m`

### `harmonic_beamformer`

- fused mean error: `305.072 m`
- fused median error: `198.114 m`

### `harmonic_music`

- fused mean error: `339.696 m`
- fused median error: `267.375 m`

## Interpretation

- The richer source helped `gcc_phat` a little, but not enough.
- `srp_phat` remained behind the source-aware methods.
- `harmonic_beamformer` improved slightly and remained the winner.
- `harmonic_music` stayed competitive but still did not beat the beamformer overall.

## Decision

Keep the current best pipeline:

- richer `drone_like` source model
- `harmonic_beamformer`
- temporal smoothing
- robust fusion
