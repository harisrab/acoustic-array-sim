# Iteration 13 — Spatial Likelihood Fusion (Fast Lane)

Date: 2026-03-23

## Hypothesis

The current bottleneck is fusion, not only the per-node estimator.

If we replace brittle ray-style fusion with a spatial likelihood field over the search area, we should get:

- better use of multiple nodes
- fewer catastrophic tail failures
- much smoother fused tracks

without changing the per-node harmonic beamformer.

---

## What Changed

In [models.py](/Users/harisrashid/repos/acoustic-array-sim/src/acoustic_array_sim/models.py):

- added `fusion_method`
- added initial tuning knobs:
  - `fusion_grid_resolution_m`
  - `fusion_bearing_sigma_deg`
  - `fusion_range_sigma_fraction`

In [analysis.py](/Users/harisrashid/repos/acoustic-array-sim/src/acoustic_array_sim/analysis.py):

- kept the incumbent `robust_rays` fusion path
- added a new `spatial_likelihood` fusion path
- each valid node contributes a likelihood over XY based on:
  - angular agreement with the node bearing
  - rough range consistency from the node's estimated range
- the best location is chosen from the combined likelihood field
- the method runs on fusion keyframes and interpolates between them to keep runtime reasonable

The per-node estimator was not changed.
This was a fusion-only experiment by design.

---

## Fast-Lane Setup

This was intentionally a reduced fast lane, not a promotion run.

To get quick signal on the fusion idea before paying full benchmark cost:

- scenario duration was reduced to `0.5 s`
- sample rate was reduced to `4000 Hz`
- GCC window / hop were reduced to `256 / 64`

This means the numbers below are **directional**, not promotable.

They answer:

> Is this fusion family promising enough to deserve a full run?

not:

> Should this become the new default today?

---

## Results

### `dev_03_corridor_close_building`

`robust_rays`

- score: `1394.082`
- median: `1405.048 m`
- p90: `2344.419 m`
- mean: `1572.598 m`
- jitter: `46.157`

`spatial_likelihood`

- score: `991.380`
- median: `1218.932 m`
- p90: `1248.277 m`
- mean: `1215.943 m`
- jitter: `0.615`

Interpretation:

- clear win
- substantially better tail
- substantially smoother track
- better central tendency too

### `dev_01_perimeter_diag_quiet`

`robust_rays`

- score: `1786.993`
- median: `1649.196 m`
- p90: `3369.031 m`
- mean: `1828.677 m`
- jitter: `53.068`

`spatial_likelihood`

- score: `1781.955`
- median: `2134.227 m`
- p90: `2386.453 m`
- mean: `2145.623 m`
- jitter: `0.170`

Interpretation:

- mixed result
- tail and stability improve sharply
- median and mean get worse
- score barely improves because the current score also punishes jitter and upper-tail behavior

### `density_sweep_04_nodes`

`robust_rays`

- score: `1569.597`
- median: `1530.826 m`
- p90: `2658.857 m`
- mean: `1697.649 m`
- jitter: `54.997`

`spatial_likelihood`

- score: `1390.835`
- median: `1680.047 m`
- p90: `1840.207 m`
- mean: `1672.460 m`
- jitter: `0.090`

Interpretation:

- strong improvement in score
- major improvement in p90 and jitter
- slight improvement in mean
- median regresses

---

## What We Learned

### 1. This fusion family is promising

The new method is not obviously cosmetic.
It materially improves:

- tail behavior
- track smoothness
- stability

and in some scenarios improves the core location error as well.

### 2. The current tuning is too smoothing-heavy

The near-zero jitter is a clue.
This is probably suppressing outliers but also over-anchoring the fused estimate in some geometries.

That likely explains why:

- `p90` improves
- but `median` sometimes worsens

### 3. This is not yet promotable

Reason:

- only reduced fast-lane scenarios were used
- runtime is still too heavy for a full sweep in the current form
- the median-regression cases need tuning before promotion

---

## Decision

Keep the `spatial_likelihood` path in the repo as an experimental candidate.

Do **not** replace the incumbent default yet.

Current status:

- promising
- worth further tuning
- not promoted

---

## Next Step

The next iteration should focus on:

1. reducing over-smoothing / temporal anchoring
2. tuning likelihood weighting:
   - bearing term
   - range term
3. making runtime cheap enough for a larger fast lane
4. rerunning against:
   - controlled density sweep
   - dev subset
   - at least one holdout

The standard remains the same:

- better `3D` displacement
- better scaling with more nodes
- no regression on holdout
