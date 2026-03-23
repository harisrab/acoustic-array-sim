# Iteration 20 — Elevation Stress-Test Trajectories

Date: 2026-03-23

## Goal

Separate azimuth accuracy from elevation accuracy using purpose-built test trajectories. Determine where the spherical array's 3D DOA breaks down.

---

## Test Trajectories Created

### 1. Azimuth Circle (`single_node_azimuth_circle.json`)
- Source orbits node at 80 m radius, fixed altitude 50 m (elevation ~17°)
- Full 360° azimuth sweep over 10 seconds
- Tests: azimuth uniformity, any preferred-axis bias

### 2. Elevation Sweep (`single_node_elevation_sweep.json`)
- Source moves from low elevation (~3°) to near-overhead (~85°)
- Fixed azimuth direction (approaching from east), 10 seconds
- Tests: elevation accuracy at steep angles, overhead singularity

---

## Results (harmonic_beamformer_3d, 2° grid)

### Azimuth Circle (fixed ~17° elevation)

| Metric | Value |
|--------|-------|
| Mean 3D angular error | **4.857°** |
| Median 3D angular error | **2.703°** |
| Mean azimuth error | **3.863°** |
| Mean elevation error | **2.611°** |
| Mean confidence | **0.864** |
| Position median error | **5.77 m** |

### Elevation Sweep (3° → 85°)

| Metric | Value |
|--------|-------|
| Mean 3D angular error | **27.08°** |
| Median 3D angular error | **29.62°** |
| Mean azimuth error | **19.25°** |
| Mean elevation error | **25.11°** |
| Mean confidence | **0.758** |
| Position median error | **48.14 m** |

### Comparison

| Metric | Azimuth Circle | Elevation Sweep | Degradation |
|--------|---------------|-----------------|-------------|
| Mean 3D error | 4.86° | 27.08° | **5.6×** |
| Mean elevation error | 2.61° | 25.11° | **9.6×** |
| Mean confidence | 0.864 | 0.758 | −12% |
| Position error | 5.77 m | 48.14 m | **8.3×** |

---

## Analysis

### What's happening at steep elevations

The beamformer degrades dramatically above ~50° elevation. Two factors:

1. **Azimuth ambiguity at steep elevation**: When the source is nearly overhead, azimuth becomes ill-defined. Small angular errors in elevation translate to large azimuth swings. This is the "gimbal lock" equivalent for spherical coordinates.

2. **Reduced horizontal baseline**: At steep elevations, the effective baseline projected onto the source direction shrinks. For a source at 80° elevation, only the vertical component of the array contributes meaningfully to angular discrimination. The 120 mm radius sphere has the same baseline in all directions, but the azimuth discrimination degrades because the angular rate of change in the horizontal plane decreases with elevation.

3. **Grid coverage at poles**: The `_unit_sphere_grid` uses uniform azimuth/elevation sampling. Near the poles (±85°), azimuth lines converge, creating redundant search directions. This doesn't hurt accuracy directly but wastes computation.

### What works well

The azimuth circle at ~17° elevation shows near-perfect performance (median 2.7° error) with uniform accuracy across all 360° of azimuth. No preferred-axis bias detected — the icosahedral mic arrangement provides symmetric coverage.

---

## Current Judgment

The spherical array is excellent for horizontal and moderate-elevation targets (up to ~40°) but breaks down at steep angles. For a drone surveillance application, this is acceptable — most drone operations occur at elevation angles below 45° relative to tower-mounted arrays. However, if a drone flies directly over a node, that node's estimates will be unreliable. This motivates the multi-node fusion strategy: nodes whose elevation angle to the target exceeds ~50° should be down-weighted or excluded from fusion.
