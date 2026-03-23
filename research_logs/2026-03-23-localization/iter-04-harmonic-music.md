# Iteration 04 — Harmonic MUSIC

## Technique

Implemented a narrowband subspace estimator:

- compute FFT windows per node
- build a covariance matrix from harmonic bins
- use the noise subspace to form a MUSIC pseudospectrum over angle
- select the direction with maximum pseudospectrum
- compare against the current harmonic beamformer winner

## Why Try This

The source is dominated by strong harmonics, which makes narrowband subspace methods a plausible next step.

## Results

### `harmonic_music`

- fused valid ratio: `1.0000`
- fused mean error: `323.784 m`
- fused median error: `245.008 m`
- fused p90 error: `740.057 m`
- fused max error: `1691.230 m`

Per-node mean bearing error:

- `node_01`: `49.549 deg`
- `node_02`: `25.605 deg`
- `node_03`: `76.416 deg`

### Comparison to current best `harmonic_beamformer`

`harmonic_beamformer` remained better on the most important metrics:

- fused mean error: `318.408 m`
- fused median error: `204.545 m`
- node mean errors: `[43.161, 14.569, 64.932] deg`

## Interpretation

- MUSIC was viable, not a failure.
- It slightly improved the fused p90 error relative to the beamformer, but lost on fused mean and fused median error.
- The added computational cost was not justified by the overall accuracy profile.

## Decision

Do not promote `harmonic_music` to the default.
Keep `harmonic_beamformer` as the best current estimator for this scenario.
