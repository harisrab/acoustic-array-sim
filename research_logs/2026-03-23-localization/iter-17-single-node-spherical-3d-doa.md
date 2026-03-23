# Iteration 17 — Single-Node Spherical 3D DOA Setup

Date: 2026-03-23

## Goal

Stop optimizing the network before proving the node.

This iteration creates a simplified single-node experiment:

- one node in the middle
- one spherical / quasi-spherical microphone array
- one source moving around it in azimuth and elevation
- one per-node `3D` direction estimate

The purpose is to answer:

> Can a single volumetric node estimate direction in 3D well enough to deserve further work?

---

## What Was Added

### 1. A dedicated spherical-array scenario

- [single_node_spherical.json](/Users/harisrashid/repos/acoustic-array-sim/examples/single_node_spherical.json)

This places:

- one node at the center of the world
- a `12`-microphone quasi-spherical geometry
- a source trajectory that changes both azimuth and elevation

### 2. A 3D per-node harmonic beamformer

In [analysis.py](/Users/harisrashid/repos/acoustic-array-sim/src/acoustic_array_sim/analysis.py):

- added `harmonic_beamformer_3d`
- added true / estimated `XYZ` direction vectors
- added elevation and `3D` angular error tracking

### 3. A dedicated single-node benchmark runner

- [single_node_benchmark.py](/Users/harisrashid/repos/acoustic-array-sim/src/acoustic_array_sim/single_node_benchmark.py)

This reports:

- azimuth error
- elevation error
- full `3D` angular error
- confidence
- crude position error from direction + estimated range

### 4. Qt app scenario override

In [qt_app.py](/Users/harisrashid/repos/acoustic-array-sim/src/acoustic_array_sim/qt_app.py):

- the app now accepts an optional scenario path argument

So the spherical scenario can be opened directly in the visualizer.

---

## Initial Result

Run:

```bash
python -m acoustic_array_sim.single_node_benchmark examples/single_node_spherical.json --methods harmonic_beamformer_3d
```

Initial full-run result:

- mean azimuth error: `176.280 deg`
- median azimuth error: `177.814 deg`
- mean `3D` angular error: `175.121 deg`
- median `3D` angular error: `177.140 deg`
- p90 `3D` angular error: `178.617 deg`
- mean elevation error: `25.051 deg`

This is not a good result.

---

## What This Means

The experiment is valuable even though the first result is poor.

It now gives a clean place to debug:

- steering convention
- geometry symmetry / ambiguity
- search-grid design
- confidence calibration
- per-node volumetric DOA quality

In other words:

the project now has a real single-node `3D` testbed instead of trying to infer node quality from network-level chaos.

---

## Current Judgment

This is a useful structural iteration, not a performance win yet.

The immediate next work should be:

1. debug the `3D` beamformer convention and ambiguity
2. compare spherical vs tetrahedral vs planar cross geometry in the same single-node harness
3. only once node-level `3D` angular error becomes sane, resume multi-node localization work
