# Iteration 12 — 3D Scoring And Project Cleanup

## Why This Change Happened

The user clarified the actual optimization target:

> the score should be the displacement between the true source position and the estimated source position in `3D` space

That exposed an inconsistency:

- the harness had started talking about source localization quality
- but the fused estimator and score were still fundamentally `XY`-oriented

This iteration aligns the estimator output and benchmark objective more honestly.

## What Changed

### 1. Added an explicit altitude estimator

In [analysis.py](/Users/harisrashid/repos/acoustic-array-sim/src/acoustic_array_sim/analysis.py):

- added per-node `estimated_range_m`
- added a simple range-based altitude estimator
- added `fused_estimate_xyz`

The current altitude estimator works like this:

- estimate per-node range from smoothed received RMS under the simulator's `1/r` propagation model
- keep the existing fused `XY` estimate from bearing fusion
- infer candidate `z` values for each node from:
  - estimated range
  - horizontal distance to fused `XY`
- choose a consensus altitude across nodes

This is still a simulator-side altitude estimator, not a final field-ready solution.
But it is honest and explicit.

### 2. Made the benchmark score true 3D displacement

In [benchmark_suite.py](/Users/harisrashid/repos/acoustic-array-sim/src/acoustic_array_sim/benchmark_suite.py):

- `valid` now keys off `fused_estimate_xyz`
- track jitter now uses `XYZ`
- `fused_estimate_error_m` now represents `3D` displacement, not just horizontal error

So the harness objective and the estimator output are now aligned.

### 3. Updated the Qt viewer

In [qt_app.py](/Users/harisrashid/repos/acoustic-array-sim/src/acoustic_array_sim/qt_app.py):

- the fused marker now uses `fused_estimate_xyz`
- stats panel now shows `Fused XYZ`
- fused error now reflects the `3D` displacement score

### 4. Deleted obsolete Streamlit viewer code

Removed:

- [app.py](/Users/harisrashid/repos/acoustic-array-sim/src/acoustic_array_sim/app.py)
- [plotly_scene.py](/Users/harisrashid/repos/acoustic-array-sim/src/acoustic_array_sim/plotly_scene.py)

Also removed stale packaging metadata files under the old `.egg-info` directory and cleaned `pyproject.toml` to drop unused dependencies:

- `streamlit`
- `plotly`
- `pyvista`
- `pyroomacoustics`

## What Stayed

These files were intentionally kept:

- [scenario.py](/Users/harisrashid/repos/acoustic-array-sim/src/acoustic_array_sim/scenario.py)
- [trajectory.py](/Users/harisrashid/repos/acoustic-array-sim/src/acoustic_array_sim/trajectory.py)
- [run.py](/Users/harisrashid/repos/acoustic-array-sim/src/acoustic_array_sim/run.py)
- [simulator.py](/Users/harisrashid/repos/acoustic-array-sim/src/acoustic_array_sim/simulator.py)
- [export_audio_sample.py](/Users/harisrashid/repos/acoustic-array-sim/src/acoustic_array_sim/export_audio_sample.py)

Reason:

- they are still part of the working core or useful artifact generation path

So the cleanup here was not "delete aggressively."
It was "delete what is truly obsolete."

## Sanity Check

Basic runtime check on [basic_scenario.json](/Users/harisrashid/repos/acoustic-array-sim/examples/basic_scenario.json):

- `fused_xyz_shape`: `(128000, 3)`
- first valid fused estimate: `(153.2, 308.5, 17.7)`
- mean `3D` error: `312.7 m`

This confirms the estimator is now producing an actual `XYZ` fused output.

## Decision

Keep.

This is a real improvement in experimental honesty and project structure.

The harness is now much closer to the actual research question:

- estimate source position
- compare to true source position
- minimize `3D` displacement

## Next Moves

1. Re-run the controlled density sweep under the new `3D` score and finish `8/10/15`
2. Add ledger entries for the density sweep itself
3. Decide whether the next major algorithmic focus should be:
   - better range estimation
   - or better multi-node fusion under increased density

