# Iteration 07 — City Benchmark Foundation

## Hypothesis

The previous benchmark was still too friendly.
If we move to a city-style deployment model with cell-tower-mounted nodes, larger geometry, structured urban noise, and simple reflections, the leaderboard should become harsher and more trustworthy.

## What Changed

### Simulator realism

- Added structured ambient noise profiles:
  - `quiet_urban`
  - `traffic_heavy`
  - `machinery_heavy`
  - `windy`
- Added simple first-order point-echo reflections from urban objects
- Added benchmark metadata directly to scenario models:
  - `benchmark_split`
  - `benchmark_tags`

### Benchmark tooling

- Added [generate_city_benchmark.py](/Users/harisrashid/repos/acoustic-array-sim/src/acoustic_array_sim/generate_city_benchmark.py)
- Added [autonomous_research.py](/Users/harisrashid/repos/acoustic-array-sim/src/acoustic_array_sim/autonomous_research.py)
- Upgraded [benchmark_suite.py](/Users/harisrashid/repos/acoustic-array-sim/src/acoustic_array_sim/benchmark_suite.py) with:
  - a stronger scoring function
  - dev / holdout aggregation
  - config export support

### Visualization artifacts

- Exported per-scenario matplotlib world renders to:
  - `/Users/harisrashid/repos/acoustic-array-sim/output/city_benchmark_configs/`

Useful examples:

- [dev_01 world](/Users/harisrashid/repos/acoustic-array-sim/output/city_benchmark_configs/dev_01_perimeter_diag_quiet/world_top_down.png)
- [dev_04 world](/Users/harisrashid/repos/acoustic-array-sim/output/city_benchmark_configs/dev_04_dense_curve_machinery/world_top_down.png)
- [holdout_02 world](/Users/harisrashid/repos/acoustic-array-sim/output/city_benchmark_configs/holdout_02_perimeter_curve_dense/world_top_down.png)

## Benchmark Design

- world size: roughly `3200 m x 3200 m`
- deployment assumption: cell towers across a dense urban sector
- node counts: `3, 4, 6, 8`
- layouts:
  - perimeter
  - asymmetric scatter
  - corridor-biased
  - dense core / sparse edge
- trajectories:
  - diagonal
  - cross-range
  - close pass
  - curved approach
  - late turn
  - edge ingress
- source profiles:
  - harmonic drone-like
  - broadband prop-heavy
  - harmonic-only
- realism:
  - structured ambient noise
  - mild / harsh hardware mismatch
  - no reflection / single wall / single building / medium canyon / dense clutter

Suite size:

- `12 dev`
- `6 holdout`

## Scoring Function

Lower is better.

Updated to a more robust form after observing that a few catastrophic fused outliers could dominate the old score.

Current benchmark score:

`score = 0.10 * fused_clipped_mean + 0.40 * fused_median + 0.15 * fused_p75 + 0.15 * fused_p90 + 0.10 * mean_bearing_error + 0.10 * jitter + 0.05 * dropout_penalty + 0.05 * false_confidence_penalty`

Where:

- `fused_clipped_mean` = mean fused error after clipping at the scenario's p95 error
- `dropout_penalty = 400 * dropout_rate`
- `false_confidence_penalty = 250 * false_confidence_rate`

This is intentionally both harsher and more robust than the earlier benchmark because a passive urban cueing layer that is confidently wrong is more dangerous than one that is merely noisy, but a few extreme explosions also should not drown out the typical behavior.

## Early Partial Results

The first city scenarios already show the benchmark has become meaningfully harder.

### `dev_01_perimeter_diag_quiet`

- `gcc_phat`: score `1824.32`, mean error `2170.7 m`, p90 `3799.4 m`
- `srp_phat`: score `1745.65`, mean error `2088.3 m`, p90 `3469.9 m`
- `harmonic_beamformer`: score `1658.74`, mean error `1974.4 m`, p90 `3344.1 m`

### `dev_02_scatter_cross_traffic`

- `gcc_phat`: score `1337.75`, mean error `1604.0 m`, p90 `2697.1 m`
- `srp_phat`: score `1444.95`, mean error `1760.5 m`, p90 `2866.6 m`
- `harmonic_beamformer`: score `1375.91`, mean error `1626.2 m`, p90 `2779.4 m`

### `dev_03_corridor_close_building`

- `gcc_phat`: score `1147.25`, mean error `1333.2 m`, p90 `2452.4 m`
- `srp_phat`: score `1166.61`, mean error `1319.8 m`, p90 `2566.3 m`
- `harmonic_beamformer`: score `1046.08`, mean error `1155.6 m`, p90 `2387.9 m`

### `dev_04_dense_curve_machinery`

- `gcc_phat`: score `1250.01`, mean error `1484.8 m`, p90 `2641.3 m`
- `srp_phat`: score `1346.48`, mean error `1592.6 m`, p90 `2699.5 m`

## Interpretation

Three things are already clear:

1. The city benchmark is much harsher than the older compact benchmark.
   The absolute errors are much larger.

2. `gcc_phat` is not surviving scale well.
   Even before the densest reflection holdouts, it is producing kilometer-scale fused error.

3. `harmonic_beamformer` still appears strongest early, but not by a comfortable margin.
   That is good.
   A benchmark that makes the winner work hard is more useful than one that flatters it.

## Decision

Keep the city benchmark suite.
This is now the right environment for the next research loop.

Do not treat the older compact suite as sufficient evidence anymore.
It is still useful for fast iteration, but the city suite should become the gating benchmark for promotion decisions.

## Next Moves

1. Finish the full city-suite leaderboard cleanly.
2. Add progress-safe result aggregation so long runs can resume without wasted work.
3. Diagnose which scenario buckets hurt the harmonic beamformer most:
   - low node count
   - heavy reflection
   - windy background
   - off-axis / late-turn geometry
4. Improve fusion before chasing new estimator families.
