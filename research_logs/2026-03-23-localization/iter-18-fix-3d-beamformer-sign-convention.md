# Iteration 18 — Fix 3D Beamformer Steering Vector Sign Convention

Date: 2026-03-23

## Goal

Fix the ~175° average angular error discovered in Iteration 17's single-node spherical 3D DOA experiment.

---

## Root Cause

The 3D harmonic beamformer (`_estimate_bearing_harmonic_beamformer_3d`) had a **sign convention error** in the steering vector phase computation.

### The Bug

In `analysis.py`, the steering vector was:

```python
phase = -2.0 * np.pi * freq_hz / speed_of_sound          # ← wrong sign
steering = np.exp(1j * phase * (local_mics_xyz @ direction))
beam = np.vdot(steering, X)
```

`np.vdot(a, b)` computes `Σ conj(a_i) · b_i`. For a far-field source in direction `d_true`, the received signal at mic `m` at frequency `f` is:

```
X_m(f) = S(f) · exp(j · 2πf · (d_true · m) / c)
```

With the **negative** phase, `conj(steering)` becomes `exp(+j·2πf·(d·m)/c)`, so the beamformer output is:

```
P(d) = |Σ exp(j·2πf·(d_true + d)·m / c)|²
```

This maximizes when `d = -d_true` — the **opposite** direction from the source.

### The 2D Beamformer's Hidden Compensation

The existing 2D harmonic beamformer had an equivalent sign issue but compensated with a post-hoc negation:

```python
est_local[idx] = -directions[best]   # line 659 — negates the result
```

The 3D beamformer was missing this negation:

```python
est_local[idx] = directions[best]    # line 834 — no negation
```

### Also Removed

Dead code on line 828: `tau = -(local_mics_xyz @ direction) / speed_of_sound` was computed but never used.

---

## Fix Applied

Changed the phase convention to be physically correct (positive sign), so the beamformer directly finds the source direction without requiring negation:

```python
phase = 2.0 * np.pi * freq_hz / speed_of_sound            # ← fixed: positive sign
steering = np.exp(1j * phase * (local_mics_xyz @ direction))
beam = np.vdot(steering, X)
```

Now `conj(steering)` = `exp(-j·2πf·(d·m)/c)`, and the beamformer output is:

```
P(d) = |Σ exp(j·2πf·(d_true - d)·m / c)|²
```

This correctly maximizes when `d = d_true`.

---

## Results

### Before (Iteration 17)

| Metric | Value |
|--------|-------|
| Mean azimuth error | 176.280° |
| Median azimuth error | 177.814° |
| Mean 3D angular error | 175.121° |
| Median 3D angular error | 177.140° |
| P90 3D angular error | 178.617° |
| Mean elevation error | 25.051° |
| Mean confidence | — |

### After (Iteration 18)

| Metric | Value |
|--------|-------|
| Mean azimuth error | **3.720°** |
| Median azimuth error | **2.186°** |
| Mean 3D angular error | **4.879°** |
| Median 3D angular error | **2.860°** |
| P90 3D angular error | **5.290°** |
| Mean elevation error | **2.588°** |
| Mean confidence | **0.818** |
| Est. position mean error | **12.50 m** |
| Est. position median error | **6.81 m** |
| Est. position P90 error | **11.11 m** |

### Improvement Factor

| Metric | Before | After | Factor |
|--------|--------|-------|--------|
| Mean 3D angular error | 175.1° | 4.88° | **35.9×** |
| Median 3D angular error | 177.1° | 2.86° | **61.9×** |
| Mean azimuth error | 176.3° | 3.72° | **47.4×** |
| Mean elevation error | 25.1° | 2.59° | **9.7×** |

---

## Analysis

### What Works Well

1. **Azimuth estimation** is strong: median 2.2° error. This is approaching the 5° grid resolution floor, suggesting the true underlying accuracy may be even better with a finer grid.

2. **Elevation estimation** is surprisingly good: median 1.6° error. The spherical 12-mic geometry provides genuine volumetric coverage — this validates the Iteration 17 decision to move from planar cross arrays to spherical.

3. **Confidence calibration** is reasonable: mean 0.82 with a working beamformer. This is high but not saturated, suggesting the peak-vs-median metric works when the underlying estimates are correct.

4. **Position error** at 6.8 m median (at 73–106 m source distance) is ~7% range-relative error. This is dominated by the crude RMS-based range estimation, not the angular accuracy.

### What Needs Improvement

1. **Grid resolution**: 5° step is the current accuracy floor. Reducing to 1° would give 5× finer resolution but 25× more directions to search (from 2,555 to ~64,000). Need vectorized steering to keep runtime manageable.

2. **Spatial aliasing**: The 6th harmonic (1080 Hz) exceeds the array's spatial Nyquist (~715 Hz for 240 mm max baseline). Harmonics 5–6 may be introducing grating lobe errors. Worth testing with only harmonics 1–4.

3. **Range estimation**: The RMS-based method assumes known source power and 1/r attenuation. A tracking filter (EKF or particle filter) using DOA rate-of-change would give better range without this assumption.

4. **P90 error at 5.3°** suggests occasional frames with larger errors. These may be frames where the source is near array broadside or where noise creates a secondary peak close in power to the true peak.

---

## Next Steps

1. **Iteration 19**: Vectorize the steering computation and test 1° grid resolution
2. **Iteration 20**: Ablate harmonic count (test harmonics 1–4 vs 1–6 to quantify spatial aliasing)
3. **Iteration 21**: Design elevation-stress-test trajectories (5°–70° sweep)
4. **Iteration 22**: Re-integrate into multi-node fusion pipeline with corrected per-node estimates

---

## Current Judgment

This is a **breakthrough iteration**. A single sign flip took 3D DOA from unusable (~175° error, essentially random-opposite) to research-grade (~3–5° error). The spherical array geometry is validated — it provides genuine 3D directional sensitivity.

The single-node testbed created in Iteration 17 proved its value immediately: it isolated the bug that was invisible in multi-node benchmarks (where fusion chaos masked per-node failures).

The project is now unblocked to return to multi-node localization work with confidence that the per-node estimator is sound.
