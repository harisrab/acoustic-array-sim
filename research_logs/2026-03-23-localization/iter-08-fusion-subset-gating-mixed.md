# Iteration 08 — Fusion Subset Gating (Mixed, Reverted)

## Hypothesis

The current city-benchmark weakness is driven more by fusion instability than by the per-node harmonic beamformer itself.
If fusion explicitly prefers mutually consistent node subsets and penalizes large frame-to-frame jumps, fused localization should improve.

## Change Attempted

Modified the robust fusion stage in [analysis.py](/Users/harisrashid/repos/acoustic-array-sim/src/acoustic_array_sim/analysis.py) to:

- score pairwise intersection candidates by multi-node consistency
- refine candidates using a subset of supporting nodes
- penalize large jumps relative to the previous fused point
- smooth the fused track more aggressively

This was intended to reduce catastrophic ray intersections and suppress bad high-confidence bearings.

## Test Cases

Targeted checks used the city benchmark with the current `harmonic_beamformer`:

- `dev_01_perimeter_diag_quiet`
- `dev_03_corridor_close_building`

These are useful contrast cases because:

- `dev_01` is sparse and geometry-limited
- `dev_03` is closer-range and more corridor-like

## Results

### `dev_03_corridor_close_building`

Previous baseline:

- mean error: `1155.62 m`
- median error: `1010.54 m`
- p90 error: `2387.86 m`
- jitter: `12.57`
- false-confidence rate: `0.8398`
- score: `1046.08`

Fusion subset gating attempt:

- mean error: `1158.88 m`
- median error: `823.61 m`
- p90 error: `2237.90 m`
- jitter: `34.37`
- false-confidence rate: `0.8447`
- score: `981.92`

Interpretation:

- score improved
- median and p90 improved
- but jitter got much worse

### `dev_01_perimeter_diag_quiet`

Previous baseline:

- mean error: `1974.38 m`
- median error: `1875.54 m`
- p90 error: `3344.15 m`
- jitter: `20.58`
- false-confidence rate: `0.9356`
- score: `1658.74`

Fusion subset gating attempt:

- mean error: `2196.30 m`
- median error: `1694.85 m`
- p90 error: `3637.18 m`
- jitter: `50.01`
- false-confidence rate: `0.9387`
- score: `1750.76`

Interpretation:

- score got worse
- mean and p90 got worse
- jitter got much worse

## Decision

Reverted.

This was not a promotion-quality improvement.
It helped one corridor-like scenario but clearly hurt the sparse geometry case.

That means the modification is too brittle to keep as the default fusion strategy.

## What This Taught Us

1. Fusion is still a real leverage point.
   The `dev_03` improvement was not imaginary.

2. But more aggressive temporal gating can easily overfit to one geometry.

3. Sparse-node layouts are still a major failure bucket.
   This supports the earlier judgment that node density and placement may matter more than a clever fusion heuristic.

## Next Moves

1. Benchmark by node count explicitly:
   - `3 nodes`
   - `4 nodes`
   - `6 nodes`
   - `8 nodes`

2. Add result aggregation by scenario bucket:
   - sparse vs dense
   - quiet vs noisy
   - reflections vs no reflections

3. Prefer changes that improve the dense-node city cases without blowing up the sparse-node baseline.

