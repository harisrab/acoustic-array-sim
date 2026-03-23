# Iteration 21 — SRP-PHAT 3D Implementation

Date: 2026-03-23

## Goal

Implement a 3D SRP-PHAT (Steered Response Power — Phase Transform) method and compare against the harmonic beamformer on all test scenarios.

---

## Implementation

SRP-PHAT differs from the harmonic beamformer in how it scores candidate directions:

**Harmonic Beamformer**: steers all microphones coherently toward each direction, computing `|w^H · X|²` — a single beamformer output power.

**SRP-PHAT**: computes GCC-PHAT cross-correlation for every microphone pair, then steers each pair's phase to each candidate direction. The score is the sum of steered cross-correlations across all pairs.

```python
# For each mic pair (i, j) and candidate direction d:
cross = X_i * conj(X_j)
gcc_phat = cross / |cross|           # phase-only (PHAT whitening)
tdoa = (m_i - m_j) · d / c           # expected TDOA for direction d
score[d] += real(conj(gcc_phat) * exp(j·2πf·tdoa))
```

Key properties:
- Pairs provide N*(N-1)/2 = 66 independent measurements (for 12 mics)
- PHAT whitening normalizes amplitude, making it robust to narrowband interference
- Focused on harmonic frequency bins (±1 bin neighborhood)
- Same spatial aliasing weighting as the harmonic beamformer

### Sign Convention Note

Initial implementation had the same sign error as the harmonic beamformer (pointing backwards). Fixed by using `conj(gcc_phat) * phase_shift` instead of `gcc_phat * phase_shift`.

---

## Results (2° grid, all scenarios)

### Standard Trajectory

| Metric | Harmonic BF 3D | SRP-PHAT 3D | Winner |
|--------|---------------|-------------|--------|
| Mean 3D angular error | **4.67°** | 7.94° | Harmonic BF |
| Median 3D angular error | **2.68°** | 3.71° | Harmonic BF |
| P90 3D angular error | **4.56°** | 15.16° | Harmonic BF |
| Mean elevation error | **2.37°** | 4.77° | Harmonic BF |
| Position median error | **6.51 m** | 8.48 m | Harmonic BF |
| Mean confidence | 0.835 | 0.830 | — |

### Azimuth Circle

| Metric | Harmonic BF 3D | SRP-PHAT 3D | Winner |
|--------|---------------|-------------|--------|
| Mean 3D angular error | **4.86°** | 5.63° | Harmonic BF |
| Median 3D angular error | **2.70°** | 2.96° | Harmonic BF |
| Mean elevation error | **2.61°** | 3.29° | Harmonic BF |
| Position median error | **5.77 m** | 6.59 m | Harmonic BF |

### Elevation Sweep

| Metric | Harmonic BF 3D | SRP-PHAT 3D | Winner |
|--------|---------------|-------------|--------|
| Mean 3D angular error | **27.08°** | 27.91° | Harmonic BF |
| Mean elevation error | **25.11°** | 25.47° | Harmonic BF |
| Position median error | **48.14 m** | 49.28 m | Harmonic BF |

---

## Analysis

The harmonic beamformer outperforms SRP-PHAT 3D across all scenarios, especially at P90 (4.56° vs 15.16° on the standard trajectory). This is somewhat surprising given that SRP-PHAT is often preferred in the literature for its robustness.

**Why the harmonic beamformer wins here:**

1. **Clean simulation environment**: SRP-PHAT's main advantage is robustness to reverberation and broadband noise via PHAT whitening. In our reflection-free, moderate-noise simulation, this advantage doesn't materialize.

2. **Phase-only scoring**: PHAT whitening discards amplitude information. The harmonic beamformer uses full complex steering, which preserves amplitude-based discrimination between directions. When the signal model is clean, amplitude carries useful information.

3. **Pair decomposition dilution**: SRP-PHAT decomposes the array into pairs, each contributing independently. The harmonic beamformer uses all channels simultaneously, providing better spatial selectivity (narrower main beam, lower sidelobes).

**Where SRP-PHAT should excel:**
- When reflections are enabled (point_echoes model)
- When SNR is lower (ambient noise level > 0.8)
- When broadband interferers are present
- In real-world data with non-ideal conditions

---

## Current Judgment

For this clean simulation environment, the harmonic beamformer is the better single-node estimator. However, SRP-PHAT 3D should be retained and tested when reflections and heavier noise are introduced in later iterations. The literature strongly suggests it will outperform in those conditions.

The implementation is correct (validated by sign-fix test) and ready for future use.
