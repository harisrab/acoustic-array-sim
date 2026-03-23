# Iteration 14 — Spatial Likelihood Retune (Reverted)

Date: 2026-03-23

## Hypothesis

Iteration 13 suggested that the spatial-likelihood fusion family was promising, but probably too smoothing-heavy.

The retune attempt aimed to:

- reduce temporal anchoring
- reduce dependence on the rough range term
- sharpen confidence weighting

with the hope of preserving:

- better p90 behavior
- much lower jitter

while recovering median accuracy.

---

## What Was Changed

This tuning pass modified the spatial-likelihood candidate by:

- reducing the range-term influence
- increasing confidence nonlinearity
- reducing temporal anchoring to the previous fused estimate
- slightly changing confidence composition

These were targeted tuning changes only.
No new estimator family was introduced.

---

## Reduced Fast-Lane Results

Same reduced fast-lane setup as iteration 13:

- `0.5 s` duration
- `4000 Hz` sample rate
- `256 / 64` window / hop

### `dev_03_corridor_close_building`

`robust_rays`

- score: `1394.082`
- median: `1405.048 m`
- p90: `2344.419 m`

`spatial_likelihood` retune

- score: `1141.498`
- median: `1359.734 m`
- p90: `1534.271 m`

Interpretation:

- still better than the incumbent
- but worse than iteration 13 on the same scenario

### `dev_01_perimeter_diag_quiet`

`robust_rays`

- score: `1786.993`
- median: `1649.196 m`
- p90: `3369.031 m`

`spatial_likelihood` retune

- score: `1891.067`
- median: `2214.567 m`
- p90: `2659.161 m`

Interpretation:

- score regressed against the incumbent
- median regressed materially
- p90 improved, but not enough to justify the regression

### `density_sweep_04_nodes`

`robust_rays`

- score: `1569.597`
- median: `1530.826 m`
- p90: `2658.857 m`

`spatial_likelihood` retune

- score: `1281.884`
- median: `1541.745 m`
- p90: `1699.625 m`

Interpretation:

- strong improvement in score and p90
- median essentially flat-to-worse

---

## Comparison To Iteration 13

This is the critical part.

Relative to the earlier spatial-likelihood candidate:

- `dev_03` got worse
- `dev_01` got worse
- `density_04` got better

So this retune did **not** improve the candidate consistently.

It traded away too much on the city cases in exchange for a cleaner density-sweep result.

That is not promotable.

---

## Decision

Revert this tuning pass.

Keep the iteration-13 spatial-likelihood candidate as the better experimental branch.

This iteration was useful because it narrowed the search:

- simply reducing temporal anchoring and range weight is not enough
- the candidate likely needs better likelihood shaping or better node subset handling, not just gentler smoothing

---

## Next Step

The next tuning direction should focus on one of:

1. best-k node subset fusion inside the likelihood field
2. stronger geometry-aware gating for poor node combinations
3. adaptive likelihood width based on confidence and local geometry

Do **not** keep this retune in the codebase.
