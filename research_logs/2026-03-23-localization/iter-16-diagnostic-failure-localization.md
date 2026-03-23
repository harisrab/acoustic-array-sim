# Iteration 16 — Diagnostic Failure Localization

Date: 2026-03-23

## Purpose

Before doing more optimization work, identify where the kilometer-scale error is actually coming from.

Three diagnostic tests were run on:

- [dev_01_perimeter_diag_quiet.json](/Users/harisrashid/repos/acoustic-array-sim/examples/city_benchmark/dev_01_perimeter_diag_quiet.json)
- using the current `spatial_likelihood` fusion path

---

## Baseline

Current full-scenario result on this case:

- score: `853.384`
- median `3D` error: `859.216 m`
- p90 `3D` error: `1683.280 m`
- mean `3D` error: `927.757 m`

This is the "something is fundamentally wrong" case.

---

## Test 1 — Oracle Bearing Test

Question:

> If fusion receives the true per-node bearings and true node-center ranges, how much error remains?

Result:

- median `XY` error: `49.673 m`
- p90 `XY` error: `99.475 m`
- mean `XY` error: `52.108 m`
- valid ratio: `1.0`

Interpretation:

- fusion + geometry are **not** the main source of the kilometer-scale failure
- the fusion floor with oracle bearings is on the order of tens of meters, not kilometers

This is the most important result in the entire diagnostic pass.

It means:

> the system is not failing mainly because triangulation is impossible

It is failing mainly because the per-node bearings being fed into fusion are bad.

---

## Test 2 — Reduced Spacing Geometry Test

Question:

> If the same scenario geometry is compressed, does the error collapse?

Method:

- scaled the world, node XY positions, object XY positions, and source trajectory XY positions by `0.5`
- kept the same node design and algorithm family

Result:

- score: `329.857`
- median `3D` error: `339.429 m`
- p90 `3D` error: `557.922 m`
- mean `3D` error: `353.610 m`

Interpretation:

- geometry matters a lot
- shrinking spacing materially improves performance
- large city baselines are amplifying the bearing errors strongly

So the deployment geometry is part of the problem, but not the only one.

---

## Test 3 — Per-Node Bearing Bias

Question:

> Are the per-node bearing estimates actually close to the truth?

Results:

### `node_01`

- mean bearing error: `90.854 deg`
- median bearing error: `92.440 deg`
- p90 bearing error: `162.793 deg`
- mean confidence: `0.790`

### `node_02`

- mean bearing error: `77.994 deg`
- median bearing error: `63.460 deg`
- p90 bearing error: `165.438 deg`
- mean confidence: `0.816`

### `node_03`

- mean bearing error: `91.362 deg`
- median bearing error: `99.246 deg`
- p90 bearing error: `159.624 deg`
- mean confidence: `0.797`

Interpretation:

- the per-node bearings are catastrophically wrong
- confidence is still high while the bearings are wrong
- this means confidence is currently miscalibrated and not trustworthy enough for fusion

This is the core failure.

---

## Final Diagnosis

The kilometer-scale error is coming from **three stacked effects**:

### 1. The per-node bearings are badly wrong

This is the primary failure mode.

### 2. Confidence is over-trusting those wrong bearings

This lets fusion act on bad evidence too aggressively.

### 3. Large city spacing amplifies the damage

When node spacing is large, even modest directional errors become large spatial misses.
Here the directional errors are not modest; they are massive.

---

## Strategic Conclusion

The good news:

- fusion is not hopeless
- the oracle test shows the geometry can support much better localization than current results suggest

The bad news:

- the present per-node estimator is not good enough for the city deployment geometry
- the immediate bottleneck is now clearly the per-node bearing estimate and its confidence calibration

So the next best research move is:

1. improve per-node bearing quality
2. improve confidence calibration
3. only then continue pushing node-scaling claims

Without that, the fusion layer is being asked to rescue garbage inputs.
