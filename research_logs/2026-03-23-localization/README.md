# Acoustic Localization Research Sprint — Benchmark Summary

This folder now tracks the localization research as a benchmark-driven process rather than a single-scenario demo.

There are now two benchmark layers:

- the original compact benchmark suite used for fast iteration
- a new city-style cell-tower benchmark suite used to pressure-test the estimator against larger geometry, urban noise, and simple reflections

## Current Default Estimator

- `harmonic_beamformer`

Reason:

- it won the multi-scenario benchmark suite
- it outperformed `gcc_phat` and `srp_phat` on aggregate fused localization error
- it previously beat `harmonic_music` on the richer-source comparison while being cheaper to run

## Current Benchmark Winner

From [iter-06-benchmark-suite.md](./iter-06-benchmark-suite.md):

- avg fused mean error: `367.553 m`
- avg fused median error: `297.980 m`
- avg fused p90 error: `799.883 m`

Compared with:

- `gcc_phat`: avg fused mean `551.022 m`
- `srp_phat`: avg fused mean `500.629 m`

## City Benchmark Status

From [iter-07-city-benchmark-foundation.md](./iter-07-city-benchmark-foundation.md):

- city-style benchmark suite generated: `18` scenarios
- split: `12 dev / 6 holdout`
- deployment model: microphone arrays mounted on urban cell towers across a roughly `2 mile x 2 mile` city sector
- structured noise profiles added: `quiet_urban`, `traffic_heavy`, `machinery_heavy`, `windy`
- simple first-order reflection model added via point-echoes from urban objects
- per-scenario matplotlib configuration renders exported to `output/city_benchmark_configs/`

Early partial results show that the city benchmark is much harsher than the earlier suite.
`gcc_phat` degrades badly, and `harmonic_beamformer` still leads early, but by a smaller margin.

## Benchmark Scenarios

- `examples/benchmark/close_pass_drone_like.json`
- `examples/benchmark/cross_range_broadbandish.json`
- `examples/benchmark/diag_drone_like.json`
- `examples/benchmark/off_axis_harmonic.json`

## City Benchmark Scenarios

- `examples/city_benchmark/manifest.json`
- `examples/city_benchmark/*.json`

## Source Audio Artifact

- `/Users/harisrashid/repos/acoustic-array-sim/output/samples/drone_like_source.wav`

## Research Log

- [iter-00-baseline-gcc-phat.md](./iter-00-baseline-gcc-phat.md)
- [iter-01-estimator-comparison.md](./iter-01-estimator-comparison.md)
- [iter-02-smoothing-and-robust-fusion.md](./iter-02-smoothing-and-robust-fusion.md)
- [iter-03-confidence-contrast-failed.md](./iter-03-confidence-contrast-failed.md)
- [iter-04-harmonic-music.md](./iter-04-harmonic-music.md)
- [iter-05-richer-source-model.md](./iter-05-richer-source-model.md)
- [iter-06-benchmark-suite.md](./iter-06-benchmark-suite.md)
- [iter-07-city-benchmark-foundation.md](./iter-07-city-benchmark-foundation.md)
- [iter-08-fusion-subset-gating-mixed.md](./iter-08-fusion-subset-gating-mixed.md)
- [iter-09-node-density-interim.md](./iter-09-node-density-interim.md)
- [iter-10-density-sweep-controlled.md](./iter-10-density-sweep-controlled.md)
- [iter-11-harness-redesign.md](./iter-11-harness-redesign.md)
- [iter-12-3d-scoring-and-cleanup.md](./iter-12-3d-scoring-and-cleanup.md)
- [iter-13-spatial-likelihood-fusion-fast-lane.md](./iter-13-spatial-likelihood-fusion-fast-lane.md)
- [iter-14-spatial-likelihood-retune-reverted.md](./iter-14-spatial-likelihood-retune-reverted.md)
- [iter-15-subset-aware-likelihood-fusion.md](./iter-15-subset-aware-likelihood-fusion.md)
- [iter-16-diagnostic-failure-localization.md](./iter-16-diagnostic-failure-localization.md)
- [iter-17-single-node-spherical-3d-doa.md](./iter-17-single-node-spherical-3d-doa.md)

## Reproduction

Single-scenario leaderboard:

```bash
cd /Users/harisrashid/repos/acoustic-array-sim
source .venv/bin/activate
python -m acoustic_array_sim.experiment_runner examples/basic_scenario.json
```

Benchmark suite:

```bash
cd /Users/harisrashid/repos/acoustic-array-sim
source .venv/bin/activate
python -m acoustic_array_sim.benchmark_suite --scenario-dir examples/benchmark
```

Generate city benchmark suite:

```bash
cd /Users/harisrashid/repos/acoustic-array-sim
source .venv/bin/activate
python -m acoustic_array_sim.generate_city_benchmark
```

Run autonomous city benchmark loop:

```bash
cd /Users/harisrashid/repos/acoustic-array-sim
source .venv/bin/activate
python -m acoustic_array_sim.autonomous_research --manifest examples/city_benchmark/manifest.json --methods gcc_phat srp_phat harmonic_beamformer --json-out output/autonomous_research_results.json
```
