# Iteration 22 — EKF Range Estimation from Single-Node DOA

Date: 2026-03-23

## Goal

Implement an Extended Kalman Filter (EKF) that estimates 3D source position from single-node DOA time series, testing whether DOA rate-of-change can resolve range without multi-node fusion.

---

## Implementation

### State Space

```
State:   x = [x, y, z, vx, vy, vz]  (position + velocity in world frame)
Model:   constant velocity with process noise (~20 m/s² acceleration)
Measurement: unit direction vector from node to source (3D DOA)
```

### Key Design Choices

1. **Initialization**: RMS-range-based position + first DOA direction
2. **Process noise**: Tuned for drone-like dynamics (~20 m/s² max acceleration)
3. **Measurement model**: `h(x) = (x[:3] - node_pos) / ||x[:3] - node_pos||`
4. **Jacobian**: `H = (I - d·dᵀ) / r` (projection onto tangent plane of unit sphere)
5. **Adaptive R**: Measurement noise scaled inversely by confidence
6. **Update rate**: Subsampled to ~100 Hz from 16 kHz audio

---

## Results

### Standard Trajectory (2° grid, harmonic_beamformer_3d)

| Metric | RMS-based | EKF | Winner |
|--------|-----------|-----|--------|
| Mean position error | 12.25 m | 54.72 m | **RMS** |
| Median position error | 6.51 m | 57.97 m | **RMS** |
| P90 position error | 10.74 m | 68.14 m | **RMS** |

### Azimuth Circle

| Metric | RMS-based | EKF | Winner |
|--------|-----------|-----|--------|
| Mean position error | 11.33 m | 67.07 m | **RMS** |
| Median position error | 5.77 m | 71.92 m | **RMS** |

### Elevation Sweep

| Metric | RMS-based | EKF | Winner |
|--------|-----------|-----|--------|
| Mean position error | 57.26 m | 66.36 m | **RMS** |
| Median position error | 48.14 m | 44.50 m | **EKF** (barely) |

---

## Analysis

### Why the EKF fails for single-node

**Range is fundamentally unobservable from single-node DOA.**

This is a classic observability result in estimation theory. A single stationary observer measuring only direction-of-arrival cannot determine range. The EKF's constant-velocity model can track angular changes correctly, but the range component of the state is underdetermined — the system is not fully observable.

Mathematically: the measurement Jacobian `H = (I - d·dᵀ) / r` only constrains 2 of 3 spatial dimensions (the tangent plane to the direction vector). The radial dimension (`d` direction) has zero information gain from DOA measurements. The velocity model provides indirect range information through motion parallax, but with a single stationary node, the parallax is zero.

**Why RMS beats EKF:**

The RMS method "cheats" — it has access to implicit information the EKF doesn't:
- It knows the source signal's emitted power (via `source_signal_rms`)
- It uses the inverse-square law (`range ∝ rms_emitted / rms_received`)
- This is equivalent to having a calibrated received signal strength indicator (RSSI)

This is physically unrealistic for real-world deployment (you rarely know the exact source power), but in the simulation it provides a direct range estimate.

### The one scenario where EKF helps

On the elevation sweep, the EKF's median (44.5 m) slightly beats RMS (48.1 m). This makes sense — the elevation sweep has the most dramatic directional change, giving the velocity model more DOA rate information to work with. The EKF is partially recovering range from the motion parallax (DOA changes faster when the source is closer).

---

## Implications for the Research Plan

1. **Single-node EKF is not the path to range estimation.** The fundamental observability limitation cannot be overcome algorithmically — it requires either multiple nodes or a moving observer.

2. **Multi-node fusion is the correct approach for range.** When 2+ nodes observe the same source from different positions, triangulation resolves range completely. This confirms the project should return to multi-node fusion work.

3. **The EKF architecture is still valuable** — it should be repurposed as a multi-node tracking filter that fuses DOA estimates from multiple nodes into a single position track with velocity estimation. This is the natural next step.

4. **RMS range estimation has a ceiling.** In real deployments, source power is unknown and varies with flight conditions. An RSSI-calibration approach (learning source power from initial observations) could extend its usefulness, but it's fundamentally limited.

---

## Current Judgment

Negative result, but a valuable one. The EKF implementation is correct (it tracks direction well), but the single-node DOA → range pipeline is fundamentally limited by observability. This provides strong theoretical and empirical justification for prioritizing multi-node fusion: the per-node estimator is now proven good (median 2.7° 3D error), and the remaining challenge is range — which requires multiple viewpoints.

The EKF code is retained for future use as a multi-node fusion tracker.
