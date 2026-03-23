# Iteration 06 — Multi-Scenario Benchmark Suite

## Goal

Stop optimizing for a single path and choose one default estimator that performs best across multiple source/trajectory regimes.

## Benchmark Scenarios

- `close_pass_drone_like.json`
- `cross_range_broadbandish.json`
- `diag_drone_like.json`
- `off_axis_harmonic.json`

These scenarios vary:

- source profile
- path geometry
- proximity to nodes
- off-axis behavior

## Estimators Compared

- `gcc_phat`
- `srp_phat`
- `harmonic_beamformer`

`harmonic_music` was not included in the full suite benchmark loop because it had already lost to `harmonic_beamformer` on the prior richer-source comparison while costing more to run.

## Per-Scenario Fused Error (mean / median / p90 meters)

### `gcc_phat`

- `close_pass_drone_like`: `595.814 / 583.949 / 1069.993`
- `cross_range_broadbandish`: `496.140 / 453.299 / 867.733`
- `diag_drone_like`: `569.114 / 507.781 / 1089.904`
- `off_axis_harmonic`: `543.018 / 482.622 / 957.005`

Aggregate:

- avg fused mean: `551.022 m`
- avg fused median: `506.913 m`
- avg fused p90: `996.159 m`

### `srp_phat`

- `close_pass_drone_like`: `498.833 / 451.934 / 888.681`
- `cross_range_broadbandish`: `507.190 / 488.818 / 831.906`
- `diag_drone_like`: `501.974 / 454.030 / 906.494`
- `off_axis_harmonic`: `494.520 / 457.742 / 884.147`

Aggregate:

- avg fused mean: `500.629 m`
- avg fused median: `463.131 m`
- avg fused p90: `877.807 m`

### `harmonic_beamformer`

- `close_pass_drone_like`: `332.342 / 253.417 / 754.323`
- `cross_range_broadbandish`: `404.145 / 352.616 / 820.283`
- `diag_drone_like`: `305.072 / 198.114 / 764.154`
- `off_axis_harmonic`: `428.654 / 387.773 / 860.773`

Aggregate:

- avg fused mean: `367.553 m`
- avg fused median: `297.980 m`
- avg fused p90: `799.883 m`

## Winner

Default estimator selected:

- `harmonic_beamformer`

Reason:

- best aggregate fused mean error
- best aggregate fused median error
- best overall benchmark score
- strongest performance across both drone-like and harmonic-only scenarios

## Decision

Use `harmonic_beamformer` as the single default estimator in this repo until a future method beats it across the benchmark suite, not just on one scenario.
