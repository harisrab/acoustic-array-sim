# Iteration 09 — Node Density Study (Interim)

## Hypothesis

Tower density may be a larger lever than additional algorithmic cleverness.
If that is true, then moving from `3` nodes to `4/6/8` nodes should reduce localization error more reliably than small fusion heuristics.

## Method

Used the city benchmark suite with the current default estimator:

- `harmonic_beamformer`

Then bucketed completed scenarios by:

- node count
- layout
- reflection regime

Analysis artifact:

- [harmonic_city_bucket_partial.json](/Users/harisrashid/repos/acoustic-array-sim/output/harmonic_city_bucket_partial.json)

Important caveat:

This is an **interim** result.
At the time of analysis, `7` city scenarios had completed.
So this is directionally useful, not the final density leaderboard.

## Interim Results By Node Count

### `3 nodes`

- count: `1`
- avg score: `1658.74`
- avg fused mean error: `1974.4 m`
- avg fused p90 error: `3344.1 m`

### `4 nodes`

- count: `2`
- avg score: `1210.99`
- avg fused mean error: `1390.9 m`
- avg fused p90 error: `2583.6 m`

### `6 nodes`

- count: `3`
- avg score: `1463.07`
- avg fused mean error: `1727.9 m`
- avg fused p90 error: `2979.9 m`

### `8 nodes`

- count: `1`
- avg score: `1450.31`
- avg fused mean error: `1689.0 m`
- avg fused p90 error: `3134.1 m`

## Interpretation

The strongest clean conclusion so far is:

> `3 nodes` is clearly weak.

Moving from `3` to `4` nodes materially improves score and fused error on the completed city cases.

What is **not** yet proven:

- that `6` or `8` nodes are automatically better than `4`

Why not:

- the current `6/8` node cases are also harder scenarios
- they include harsher clutter, denser reflections, or tougher trajectories
- so raw bucket averages are still partly confounded by scenario difficulty

So the right reading is:

- sparse deployment is bad
- modest redundancy helps
- denser deployment probably helps, but the current partial data does not isolate density cleanly enough yet

## Interim Results By Layout

Completed scenarios suggest:

- `equally_spaced_perimeter` is currently worst among the completed layouts
- `corridor_biased` and `dense_core_sparse_edge` look more promising

This is strategically important.
It suggests tower geometry relative to likely ingress corridors may matter more than simple even spacing.

## Interim Results By Reflection Regime

Interesting partial signal:

- `none`: not actually best
- `single_building`: best among completed reflection buckets
- `single_wall` / `medium_urban_canyon` / `dense_reflective_clutter`: worse

That likely means:

- closer / more favorable geometry can dominate reflection burden
- not all reflections are equally destructive
- scenario geometry still matters as much as environment realism

## Decision

Keep the current default estimator.
Do not promote any new fusion trick based on the density study yet.

The main strategic takeaway is not an estimator change.
It is a deployment one:

- `3 nodes` is too weak
- `4+ nodes` is the minimum interesting city configuration

## Next Moves

1. Finish the full density study across all `18` city scenarios.
2. Create a balanced mini-suite where only node count changes while everything else stays fixed.
3. Compare:
   - `3 vs 4 vs 6 vs 8` nodes
   - same trajectory
   - same source profile
   - same noise
   - same reflection regime

That will isolate density cleanly.

Until then, the safest board-level conclusion is:

> improving tower coverage density is likely a higher-leverage path than chasing another small fusion heuristic.

