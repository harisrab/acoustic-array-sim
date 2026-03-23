# Iteration 15 — Subset-Aware Spatial Likelihood Fusion

Date: 2026-03-23

## Hypothesis

If the spatial-likelihood fusion field is being poisoned by weak or redundant node combinations, then selecting a smaller, geometry-healthier subset of nodes per frame should help the likelihood fusion scale better as node count increases.

This iteration specifically targeted:

- node-subset selection inside the likelihood fusion path
- minimum angular separation between selected node bearings
- forcing the fusion field to use fewer, more informative nodes when many nodes are present

---

## What Changed

In [models.py](/Users/harisrashid/repos/acoustic-array-sim/src/acoustic_array_sim/models.py):

- added:
  - `fusion_subset_k`
  - `fusion_min_angle_sep_deg`

In [analysis.py](/Users/harisrashid/repos/acoustic-array-sim/src/acoustic_array_sim/analysis.py):

- updated `spatial_likelihood` fusion to:
  - rank valid nodes by confidence
  - select up to `k` nodes
  - prefer selected bearings that are not too geometrically redundant
  - fall back safely if too few well-separated nodes are available

The per-node estimator did not change.

---

## Reduced Fast-Lane Results

As with the prior fusion iteration, this used a reduced fast lane:

- `0.5 s`
- `4000 Hz`
- `256 / 64` window / hop

These results are for directional learning, not promotion.

### `dev_03_corridor_close_building`

`robust_rays`

- score: `1394.082`
- median: `1405.048 m`
- p90: `2344.419 m`

`spatial_likelihood`

- score: `991.380`
- median: `1218.932 m`
- p90: `1248.277 m`

### `dev_01_perimeter_diag_quiet`

`robust_rays`

- score: `1786.993`
- median: `1649.196 m`
- p90: `3369.031 m`

`spatial_likelihood`

- score: `1781.955`
- median: `2134.227 m`
- p90: `2386.453 m`

### `density_sweep_04_nodes`

`robust_rays`

- score: `1569.597`
- median: `1530.826 m`
- p90: `2658.857 m`

`spatial_likelihood`

- score: `1390.835`
- median: `1680.047 m`
- p90: `1840.207 m`

### `density_sweep_06_nodes`

`robust_rays`

- score: `2159.203`
- median: `2224.190 m`
- p90: `3862.236 m`

`spatial_likelihood`

- score: `1458.419`
- median: `1725.002 m`
- p90: `2014.286 m`

---

## What We Learned

### 1. The likelihood fusion family continues to look stronger than ray fusion

Especially once node count increases, the gap becomes meaningful.

The `6-node` reduced density case is the strongest evidence so far:

- much better score
- much better median
- much better p90
- much lower jitter

That is exactly the direction we were trying to prove.

### 2. The subset logic did not visibly change the 4-node fast lane

This is not surprising in hindsight.

With only `4` nodes, there is not much redundancy to prune.
So the subset-aware logic is unlikely to matter much there.

Its value should show up more clearly when:

- `6+` nodes are available
- multiple decent but redundant bearings exist at the same time

### 3. The quiet perimeter city case is still a problem

`dev_01_perimeter_diag_quiet` remains the awkward case:

- tail behavior improves
- jitter improves dramatically
- but median accuracy remains worse than the incumbent

So the candidate is promising, but not yet uniformly stronger.

---

## Decision

Keep the subset-aware spatial-likelihood fusion path.

Do **not** promote it yet.

Why:

- it looks strongest so far for `6+` node scaling
- but the city quiet-perimeter case still resists
- this needs a larger fast lane and at least one reduced holdout before promotion

---

## Strategic Meaning

This iteration is important because it gives the first cleaner evidence that the research direction is correct:

> likelihood-style fusion appears much better positioned than ray fusion to benefit from higher node counts

That does **not** prove the final system yet.
But it is the first sign that scaling with node density may be unlockable by fusion design rather than estimator cleverness alone.

---

## Next Step

The next research move should be:

1. run a reduced `3 / 4 / 6 / 8 / 10 / 15` density fast lane using `spatial_likelihood`
2. compare node-scaling behavior directly against `robust_rays`
3. add one reduced holdout city case with `6+` nodes
4. only then decide whether this fusion family has earned promotion to a fuller run
