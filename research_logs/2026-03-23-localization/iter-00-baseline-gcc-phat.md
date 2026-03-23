# Iteration 00 — Baseline GCC-PHAT

## Technique

- Use GCC-PHAT on short windows from `node.audio`
- Convert estimated pairwise delays into a local bearing with least-squares TDOA solve
- Fuse node bearings with line intersection

## Why This Baseline

This is the most standard first pass for microphone-array localization from raw audio. It also removes the previous unrealistic debug path that used oracle geometric delays.

## Result

- fused valid ratio: `0.9973`
- fused mean error: `607.225 m`
- fused median error: `547.332 m`
- fused p90 error: `1157.786 m`
- fused max error: `1894.147 m`

Per-node mean bearing error:

- `node_01`: `69.283 deg`
- `node_02`: `63.635 deg`
- `node_03`: `70.255 deg`

## Interpretation

- The estimator is now honest, but weak.
- The source is mostly harmonic / narrowband, which is a bad fit for vanilla GCC-PHAT.
- Bearing is often smooth-but-wrong, and fusion amplifies those errors.

## Decision

Do not keep GCC-PHAT as the main estimator for this scenario.
