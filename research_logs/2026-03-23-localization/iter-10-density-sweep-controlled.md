# Iteration 10 — Controlled Density Sweep (Partial Log)

## Purpose

This sweep was designed to isolate **node count** as a variable.

Everything else was held fixed:

- same world size
- same source profile
- same trajectory
- same noise profile
- same reflection objects
- same hardware imperfection model
- same estimator: `harmonic_beamformer`

The only intended variable was:

- `3`
- `4`
- `6`
- `8`
- `10`
- `15`

## Sweep Setup

Generator:

- [generate_density_sweep.py](/Users/harisrashid/repos/acoustic-array-sim/src/acoustic_array_sim/generate_density_sweep.py)

Manifest:

- [manifest.json](/Users/harisrashid/repos/acoustic-array-sim/examples/density_sweep/manifest.json)

Saved partial results:

- [density_sweep_results.json](/Users/harisrashid/repos/acoustic-array-sim/output/density_sweep_results.json)

Saved configuration renders:

- [3 nodes](/Users/harisrashid/repos/acoustic-array-sim/output/density_sweep_configs/density_sweep_03_nodes/world_top_down.png)
- [4 nodes](/Users/harisrashid/repos/acoustic-array-sim/output/density_sweep_configs/density_sweep_04_nodes/world_top_down.png)
- [6 nodes](/Users/harisrashid/repos/acoustic-array-sim/output/density_sweep_configs/density_sweep_06_nodes/world_top_down.png)

## Important Caveat

This log is intentionally marked **partial**.

The rerun under the updated median-heavy benchmark score completed for:

- `3 nodes`
- `4 nodes`
- `6 nodes`

It did **not** complete for:

- `8 nodes`
- `10 nodes`
- `15 nodes`

before the run was interrupted.

So this note captures the controlled result we actually have, not the one we wish we had.

## Results Under Current Robust Score

### `3 nodes`

- score: `1740.78`
- fused median error: `1741.6 m`
- fused p90 error: `3135.7 m`

### `4 nodes`

- score: `1635.74`
- fused median error: `1608.7 m`
- fused p90 error: `2956.1 m`

### `6 nodes`

- score: `1662.21`
- fused median error: `1657.6 m`
- fused p90 error: `3037.7 m`

## Earlier Directional Observations Before Score Update

Before the score was made more median-heavy, the in-progress sweep had also shown:

- `8 nodes`: score about `1527.89`
- `10 nodes`: score about `1597.09`

Those values were produced under the older scoring function, so they should be treated as **directional only**, not final benchmark numbers.

## Interpretation

Even with the partial controlled sweep, one useful conclusion is already stable:

> `4 nodes` is better than `3 nodes`.

That supports the earlier city-benchmark inference that `3` is too sparse to be interesting.

What is also interesting:

- `6 nodes` did **not** clearly beat `4 nodes` in the completed controlled rerun

That is strategically important because it suggests the current system is not yet exploiting added node count efficiently.

So the constraint may now be less:

- "we need more nodes at any cost"

and more:

- "we need a fusion and confidence stack that can benefit from extra nodes instead of merely tolerating them"

## Decision

Keep this as a partial but valid result.
Do not overclaim the density curve beyond `6 nodes` yet.

The current board-level conclusion is:

- `3 nodes` is weak
- `4 nodes` is better
- more nodes do not automatically help under the current fusion stack

## Next Moves

1. Finish the controlled rerun for `8/10/15` under the new robust score.
2. Add diagnostics for why extra nodes are not compounding:
   - inconsistent bearings
   - overconfident bad nodes
   - fusion subset instability
3. Compare a second density sweep with:
   - perimeter layout
   - corridor-biased layout

That will tell us whether the bottleneck is density alone or density-plus-layout.

