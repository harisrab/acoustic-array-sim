# Iteration 02 — Temporal Smoothing And Robust Fusion

## Techniques Added

### 1. Bearing smoothing

- Confidence-weighted smoothing on the per-node 2D bearing unit vectors
- Purpose: reduce frame-to-frame jitter without forcing angle wrap artifacts

### 2. Robust fusion

- Replace naive least-squares line fusion with pairwise candidate intersections
- Reject near-parallel line pairs
- Reject candidates far outside a padded world box
- Score candidate intersections by angular consistency with all active node bearings
- Blend with previous fused point to reduce catastrophic jumps

## Result

Using `harmonic_beamformer` plus smoothing plus robust fusion:

- fused valid ratio: `1.0000`
- fused mean error: `318.408 m`
- fused median error: `204.545 m`
- fused p90 error: `833.975 m`
- fused max error: `1533.148 m`

Per-node mean bearing error:

- `node_01`: `43.161 deg`
- `node_02`: `14.569 deg`
- `node_03`: `64.932 deg`

## Improvement vs Iteration 01 harmonic beamformer

- fused mean error improved from `344.897 m` to `318.408 m`
- fused median error improved from `243.994 m` to `204.545 m`
- catastrophic fusion behavior was reduced materially

## Interpretation

- Smoothing and robust gating do not fix bad node bearings, but they do stop fusion from exploding as badly.
- `node_02` is carrying a large portion of the localization quality in this scenario.
- `node_01` and especially `node_03` still need better per-node bearing estimation.

## Decision

Keep this fusion pipeline as the current best version.
