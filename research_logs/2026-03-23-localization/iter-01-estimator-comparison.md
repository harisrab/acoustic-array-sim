# Iteration 01 — Estimator Family Comparison

## Techniques Added

Two new estimators were implemented and compared against GCC-PHAT:

1. `srp_phat`
2. `harmonic_beamformer`

### SRP-PHAT

- Evaluate an angle grid
- For each candidate direction, score pairwise GCC-PHAT correlation at the predicted TDOA
- Pick the angle with maximum steered response power

### Harmonic Beamformer

- Use FFT windows on each node
- Evaluate candidate directions over an angle grid
- For each harmonic bin, phase-align microphones according to the candidate steering direction
- Sum coherent energy across microphones and harmonics
- Pick the angle with maximum beamformed power

This is more appropriate when the source is dominated by tonal harmonic structure.

## Results

### `gcc_phat`

- fused mean error: `607.225 m`
- fused median error: `547.332 m`
- node mean bearing errors: `[69.283, 63.635, 70.255] deg`

### `srp_phat`

- fused mean error: `494.473 m`
- fused median error: `447.364 m`
- node mean bearing errors: `[147.199, 144.882, 146.022] deg`

### `harmonic_beamformer`

- fused mean error: `344.897 m`
- fused median error: `243.994 m`
- node mean bearing errors: `[44.104, 16.761, 67.855] deg`

## Interpretation

- SRP-PHAT helped fusion somewhat, but the node bearings were still very poor.
- Harmonic beamforming was the clear winner on this source class.
- The big gain came from matching the estimator to the signal physics instead of treating the source like generic broadband sound.

## Decision

Promote `harmonic_beamformer` to the default `bearing_method` in the scenario.
