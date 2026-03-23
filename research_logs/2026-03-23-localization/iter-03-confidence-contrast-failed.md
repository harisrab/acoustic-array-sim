# Iteration 03 — Confidence Contrast Tweak (Failed)

## Technique Tried

Modify beamformer confidence to depend more strongly on:

- separation between the best and second-best angle peaks
- score sharpness relative to the median / spread

The goal was to downweight ambiguous angle responses more aggressively so fusion would trust only clear peaks.

## Result

This did **not** improve the winning harmonic-beamformer pipeline.

Observed regression:

- harmonic fused mean error worsened from `318.408 m` to `339.797 m`
- harmonic fused median error worsened from `204.545 m` to `276.245 m`

## Interpretation

- The peak-contrast heuristic was too aggressive or not aligned with the actual failure modes.
- It likely reduced confidence on frames that still contained useful directional information.
- The previous, simpler confidence signal worked better once smoothing and robust fusion were already in place.

## Decision

Revert this tweak and keep the earlier confidence formulation.
