# Iteration 11 — Harness Redesign

## Why This Change Happened

The research process had started to sprawl.

Problems:

- too many ad hoc result JSONs in `output/`
- the harness rules were implied rather than explicit
- there was no append-only results ledger
- scoring had drifted toward a mean-heavy view that could be distorted by outliers

This iteration reorganizes the project around a fixed experimental harness.

## Fixed Harness

Added [harness.py](/Users/harisrashid/repos/acoustic-array-sim/src/acoustic_array_sim/harness.py) to define the fixed parts of the system.

Fixed components now explicitly include:

- scenario manifests
- scoring function
- dev / holdout split
- output schema
- plotting / export code

Mutable surfaces are now explicitly framed as:

- node design / node geometry
- per-node estimator
- fusion logic
- confidence calibration

This is the right boundary.

## Results Ledger

Added [results_ledger.py](/Users/harisrashid/repos/acoustic-array-sim/src/acoustic_array_sim/results_ledger.py).

This creates an append-only JSONL ledger at:

- [results_ledger.jsonl](/Users/harisrashid/repos/acoustic-array-sim/research_logs/2026-03-23-localization/results_ledger.jsonl)

`autonomous_research.py` now appends:

- per-scenario results
- benchmark summary rows

This replaces the need to treat random output JSON files as the history of the project.

## Scoring Update

The benchmark now uses a more robust score in [benchmark_suite.py](/Users/harisrashid/repos/acoustic-array-sim/src/acoustic_array_sim/benchmark_suite.py):

- `fused_clipped_mean_error_m`
- `fused_median_error_m`
- `fused_p75_error_m`
- `fused_p90_error_m`
- bearing error
- jitter
- dropout penalty
- false-confidence penalty

This is the correct direction.

## Important Constraint

The user stated that the true objective is the displacement between:

- predicted drone location
- true drone location

in `3D`.

Current reality:

- the simulator's fused estimator is still primarily an `XY` localization system
- the benchmark score therefore still evaluates horizontal displacement rather than a full `XYZ` estimate

So the harness is now better organized, but the scoring objective and estimator output are still not fully aligned.

That creates a future requirement:

> either add a real altitude estimator, or explicitly label the current score as horizontal localization error rather than full 3D localization error

Do not fake 3D by inserting a guessed `z`.

## Cleanup

Deleted obsolete ad hoc output files:

- old benchmark summary JSONs
- old partial method JSONs

The project should now treat:

- markdown logs
- scenario manifests
- config renders
- the append-only results ledger

as the canonical research spine.

## Next Moves

1. Run all future research through `autonomous_research.py`
2. Append every experiment to the ledger
3. Keep the fixed harness fixed during a research phase
4. Decide whether the next major step is:
   - true `3D` estimation
   - or better `XY` fusion and confidence before adding altitude

