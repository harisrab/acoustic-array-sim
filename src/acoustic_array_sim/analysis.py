from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .models import NodeConfig, Scenario, WorldObjectConfig
from .signal import generate_source_signal
from .trajectory import sample_trajectory


def rotate_local_points_z(points: np.ndarray, yaw_deg: float) -> np.ndarray:
    yaw_rad = np.deg2rad(yaw_deg)
    c = np.cos(yaw_rad)
    s = np.sin(yaw_rad)
    rotation = np.array(
        [
            [c, -s, 0.0],
            [s, c, 0.0],
            [0.0, 0.0, 1.0],
        ],
        dtype=np.float64,
    )
    return points @ rotation.T


def rotate_world_points_to_local_xy(points_xy: np.ndarray, yaw_deg: float) -> np.ndarray:
    yaw_rad = np.deg2rad(yaw_deg)
    c = np.cos(yaw_rad)
    s = np.sin(yaw_rad)
    rotation = np.array(
        [
            [c, s],
            [-s, c],
        ],
        dtype=np.float64,
    )
    return points_xy @ rotation.T


def _unit_xy(vectors_xy: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(vectors_xy, axis=1, keepdims=True)
    safe = np.where(norms > 1e-9, norms, 1.0)
    unit = vectors_xy / safe
    unit[norms[:, 0] <= 1e-9] = 0.0
    return unit


def _angle_from_xy(vectors_xy: np.ndarray) -> np.ndarray:
    return np.rad2deg(np.arctan2(vectors_xy[:, 1], vectors_xy[:, 0])).astype(np.float32)


def _angle_error_deg(a_deg: np.ndarray, b_deg: np.ndarray) -> np.ndarray:
    diff = (a_deg - b_deg + 180.0) % 360.0 - 180.0
    return np.abs(diff).astype(np.float32)


def _elevation_from_xyz(vectors_xyz: np.ndarray) -> np.ndarray:
    horiz = np.linalg.norm(vectors_xyz[:, :2], axis=1)
    return np.rad2deg(np.arctan2(vectors_xyz[:, 2], np.maximum(horiz, 1e-9))).astype(np.float32)


def _angular_error_xyz_deg(a_xyz: np.ndarray, b_xyz: np.ndarray) -> np.ndarray:
    a_unit = _unit_xyz(a_xyz.astype(np.float64))
    b_unit = _unit_xyz(b_xyz.astype(np.float64))
    dot = np.sum(a_unit * b_unit, axis=1)
    return np.rad2deg(np.arccos(np.clip(dot, -1.0, 1.0))).astype(np.float32)


def _smooth_unit_vectors(vectors_xy: np.ndarray, confidence: np.ndarray, window_len: int) -> tuple[np.ndarray, np.ndarray]:
    if window_len <= 1:
        return _unit_xy(vectors_xy).astype(np.float32), confidence.astype(np.float32)

    kernel = np.ones(window_len, dtype=np.float64)
    weights = np.clip(confidence.astype(np.float64), 1e-4, None)
    weighted_x = vectors_xy[:, 0] * weights
    weighted_y = vectors_xy[:, 1] * weights
    smooth_w = np.convolve(weights, kernel, mode="same")
    smooth_x = np.convolve(weighted_x, kernel, mode="same") / np.maximum(smooth_w, 1e-6)
    smooth_y = np.convolve(weighted_y, kernel, mode="same") / np.maximum(smooth_w, 1e-6)
    smooth_vec = np.column_stack([smooth_x, smooth_y])
    smooth_vec = _unit_xy(smooth_vec)
    smooth_conf = np.clip(smooth_w / np.max(smooth_w), 0.0, 1.0)
    return smooth_vec.astype(np.float32), smooth_conf.astype(np.float32)


def _fuse_bearing_lines(
    node_positions_xy: np.ndarray,
    bearing_world_xy: np.ndarray,
    confidence: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    sample_count = bearing_world_xy.shape[0]
    fused_xy = np.full((sample_count, 2), np.nan, dtype=np.float32)
    fused_confidence = np.zeros(sample_count, dtype=np.float32)

    eye = np.eye(2, dtype=np.float64)
    for frame_idx in range(sample_count):
        dirs = bearing_world_xy[frame_idx]
        conf = confidence[frame_idx]
        valid = (conf > 0.05) & (np.linalg.norm(dirs, axis=1) > 1e-6)
        if np.count_nonzero(valid) < 2:
            continue

        lhs = np.zeros((2, 2), dtype=np.float64)
        rhs = np.zeros(2, dtype=np.float64)
        used_conf = conf[valid]
        for p, d, w in zip(node_positions_xy[valid], dirs[valid], used_conf):
            unit_d = d / max(1e-9, float(np.linalg.norm(d)))
            projector = eye - np.outer(unit_d, unit_d)
            weight = float(w) ** 2
            lhs += weight * projector
            rhs += weight * (projector @ p)

        if np.linalg.matrix_rank(lhs) < 2:
            continue

        fused = np.linalg.solve(lhs, rhs)
        fused_xy[frame_idx] = fused.astype(np.float32)
        fused_confidence[frame_idx] = float(np.clip(np.mean(used_conf), 0.0, 1.0))

    return fused_xy, fused_confidence


def _line_intersection_2d(p1: np.ndarray, d1: np.ndarray, p2: np.ndarray, d2: np.ndarray) -> np.ndarray | None:
    a = np.array([[d1[0], -d2[0]], [d1[1], -d2[1]]], dtype=np.float64)
    b = np.array([p2[0] - p1[0], p2[1] - p1[1]], dtype=np.float64)
    if np.linalg.matrix_rank(a) < 2:
        return None
    t = np.linalg.solve(a, b)[0]
    return p1 + t * d1


def _fuse_bearing_lines_robust(
    node_positions_xy: np.ndarray,
    bearing_world_xy: np.ndarray,
    confidence: np.ndarray,
    world_width_m: float,
    world_height_m: float,
) -> tuple[np.ndarray, np.ndarray]:
    sample_count = bearing_world_xy.shape[0]
    fused_xy = np.full((sample_count, 2), np.nan, dtype=np.float32)
    fused_confidence = np.zeros(sample_count, dtype=np.float32)
    previous: np.ndarray | None = None

    for frame_idx in range(sample_count):
        dirs = bearing_world_xy[frame_idx]
        conf = confidence[frame_idx]
        valid = (conf > 0.12) & (np.linalg.norm(dirs, axis=1) > 1e-6)
        valid_idx = np.where(valid)[0]
        if len(valid_idx) < 2:
            if previous is not None:
                fused_xy[frame_idx] = previous.astype(np.float32)
                fused_confidence[frame_idx] = 0.0
            continue

        candidates: list[tuple[np.ndarray, float]] = []
        for i_pos, i in enumerate(valid_idx):
            for j in valid_idx[i_pos + 1 :]:
                d1 = dirs[i] / max(1e-9, float(np.linalg.norm(dirs[i])))
                d2 = dirs[j] / max(1e-9, float(np.linalg.norm(dirs[j])))
                angle_sep = np.degrees(np.arccos(np.clip(np.abs(np.dot(d1, d2)), 0.0, 1.0)))
                if angle_sep < 8.0:
                    continue
                candidate = _line_intersection_2d(node_positions_xy[i], d1, node_positions_xy[j], d2)
                if candidate is None:
                    continue
                if not (
                    -0.5 * world_width_m <= candidate[0] <= 1.5 * world_width_m
                    and -0.5 * world_height_m <= candidate[1] <= 1.5 * world_height_m
                ):
                    continue

                residuals = []
                for k in valid_idx:
                    dk = dirs[k] / max(1e-9, float(np.linalg.norm(dirs[k])))
                    rel = candidate - node_positions_xy[k]
                    rel_norm = float(np.linalg.norm(rel))
                    if rel_norm < 1e-9:
                        residuals.append(0.0)
                        continue
                    rel_u = rel / rel_norm
                    residuals.append((1.0 - float(np.dot(rel_u, dk))) * float(conf[k]))
                score = float(np.sum(residuals))
                candidates.append((candidate, score))

        if not candidates:
            if previous is not None:
                fused_xy[frame_idx] = previous.astype(np.float32)
                fused_confidence[frame_idx] = 0.0
            continue

        candidates.sort(key=lambda item: item[1])
        candidate = candidates[0][0]
        if previous is not None:
            candidate = 0.75 * previous + 0.25 * candidate
        previous = candidate
        fused_xy[frame_idx] = candidate.astype(np.float32)
        fused_confidence[frame_idx] = float(np.clip(np.mean(conf[valid_idx]), 0.0, 1.0))

    return fused_xy, fused_confidence


def _fuse_spatial_likelihood(
    node_positions_xy: np.ndarray,
    bearing_world_xy: np.ndarray,
    confidence: np.ndarray,
    estimated_ranges_m: np.ndarray,
    world_width_m: float,
    world_height_m: float,
    grid_resolution_m: float,
    bearing_sigma_deg: float,
    range_sigma_fraction: float,
    subset_k: int,
    min_angle_sep_deg: float,
    frame_stride: int,
) -> tuple[np.ndarray, np.ndarray]:
    sample_count = bearing_world_xy.shape[0]
    fused_xy = np.full((sample_count, 2), np.nan, dtype=np.float32)
    fused_confidence = np.zeros(sample_count, dtype=np.float32)

    x_coords = np.arange(0.0, world_width_m + grid_resolution_m, grid_resolution_m, dtype=np.float64)
    y_coords = np.arange(0.0, world_height_m + grid_resolution_m, grid_resolution_m, dtype=np.float64)
    xx, yy = np.meshgrid(x_coords, y_coords, indexing="xy")
    grid_points = np.column_stack([xx.ravel(), yy.ravel()])
    bearing_sigma_rad = np.deg2rad(bearing_sigma_deg)

    keyframes = np.arange(0, sample_count, max(1, frame_stride), dtype=np.int64)
    if keyframes[-1] != sample_count - 1:
        keyframes = np.append(keyframes, sample_count - 1)
    fused_key_xy = np.full((len(keyframes), 2), np.nan, dtype=np.float64)
    fused_key_conf = np.zeros(len(keyframes), dtype=np.float64)
    previous: np.ndarray | None = None
    for key_idx, frame_idx in enumerate(keyframes):
        dirs = bearing_world_xy[frame_idx]
        conf = confidence[frame_idx]
        ranges = estimated_ranges_m[frame_idx]
        valid = (conf > 0.08) & (np.linalg.norm(dirs, axis=1) > 1e-6)
        if np.count_nonzero(valid) < 2:
            if previous is not None:
                fused_key_xy[key_idx] = previous
            continue

        valid_idx = np.where(valid)[0]
        if subset_k > 0 and len(valid_idx) > subset_k:
            ranked = sorted(valid_idx, key=lambda idx: float(conf[idx]), reverse=True)
            selected: list[int] = []
            for idx in ranked:
                cand = dirs[idx] / max(1e-9, float(np.linalg.norm(dirs[idx])))
                if not selected:
                    selected.append(idx)
                else:
                    ok = True
                    for chosen in selected:
                        chosen_dir = dirs[chosen] / max(1e-9, float(np.linalg.norm(dirs[chosen])))
                        angle_sep = np.degrees(np.arccos(np.clip(np.abs(np.dot(cand, chosen_dir)), 0.0, 1.0)))
                        if angle_sep < min_angle_sep_deg:
                            ok = False
                            break
                    if ok:
                        selected.append(idx)
                if len(selected) >= subset_k:
                    break
            if len(selected) < 2:
                selected = ranked[: max(2, min(subset_k, len(ranked)))]
            valid_idx = np.array(sorted(selected), dtype=np.int64)

        log_likelihood = np.zeros(len(grid_points), dtype=np.float64)
        used_conf = conf[valid_idx]
        for idx in valid_idx:
            rel = grid_points - node_positions_xy[idx][None, :]
            rel_norm = np.linalg.norm(rel, axis=1)
            rel_unit = np.divide(rel, np.maximum(rel_norm[:, None], 1e-9))
            dot = np.clip(rel_unit @ dirs[idx], -1.0, 1.0)
            angle_err = np.arccos(dot)
            bearing_term = -0.5 * (angle_err / bearing_sigma_rad) ** 2

            est_range = float(ranges[idx])
            range_sigma = max(20.0, est_range * range_sigma_fraction)
            range_term = -0.5 * ((rel_norm - est_range) / range_sigma) ** 2

            weight = max(0.05, float(conf[idx]))
            log_likelihood += weight * (bearing_term + 0.35 * range_term)

        best_idx = int(np.argmax(log_likelihood))
        best_xy = grid_points[best_idx]

        # refine locally around the best grid cell with a small weighted average
        scores = log_likelihood - np.max(log_likelihood)
        local_mask = scores > -2.5
        if np.any(local_mask):
            weights = np.exp(scores[local_mask])
            refined = np.sum(grid_points[local_mask] * weights[:, None], axis=0) / np.maximum(np.sum(weights), 1e-9)
            best_xy = refined

        if previous is not None:
            best_xy = 0.65 * previous + 0.35 * best_xy
        previous = best_xy
        fused_key_xy[key_idx] = best_xy.astype(np.float32)

        top_score = float(np.max(log_likelihood))
        mean_score = float(np.mean(log_likelihood))
        spread = float(np.std(log_likelihood))
        conf_from_peak = max(0.0, (top_score - mean_score) / max(spread, 1e-6))
        fused_key_conf[key_idx] = float(np.clip(0.2 * np.mean(used_conf) + 0.15 * conf_from_peak, 0.0, 1.0))

    valid_keys = ~np.isnan(fused_key_xy[:, 0])
    if np.count_nonzero(valid_keys) == 0:
        return fused_xy, fused_confidence

    key_x = keyframes[valid_keys].astype(np.float64)
    full_x = np.arange(sample_count, dtype=np.float64)
    for axis in range(2):
        fused_xy[:, axis] = np.interp(
            full_x,
            key_x,
            fused_key_xy[valid_keys, axis],
            left=fused_key_xy[valid_keys][0, axis],
            right=fused_key_xy[valid_keys][-1, axis],
        ).astype(np.float32)
    fused_confidence[:] = np.interp(
        full_x,
        key_x,
        fused_key_conf[valid_keys],
        left=fused_key_conf[valid_keys][0],
        right=fused_key_conf[valid_keys][-1],
    ).astype(np.float32)

    return fused_xy, fused_confidence


def resolve_microphone_world_positions(node: NodeConfig) -> np.ndarray:
    node_position = np.asarray(node.position_m, dtype=np.float64)
    local_mics = np.asarray(node.microphones_m, dtype=np.float64)
    rotated = rotate_local_points_z(local_mics, node.yaw_deg)
    return rotated + node_position[None, :]


def fractional_delay(signal: np.ndarray, delay_s: np.ndarray, sample_rate_hz: int) -> np.ndarray:
    sample_times = np.arange(signal.shape[0], dtype=np.float64)
    shifted_index = sample_times - (delay_s * sample_rate_hz)
    return np.interp(shifted_index, sample_times, signal, left=0.0, right=0.0).astype(np.float32)


def _colored_noise(sample_count: int, sample_rate_hz: int, profile: str, rng: np.random.Generator) -> np.ndarray:
    if profile == "none":
        return np.zeros(sample_count, dtype=np.float32)

    freqs = np.fft.rfftfreq(sample_count, d=1.0 / sample_rate_hz)
    spectrum = rng.normal(0.0, 1.0, size=len(freqs)) + 1j * rng.normal(0.0, 1.0, size=len(freqs))

    if profile == "quiet_urban":
        envelope = 0.6 / np.maximum(freqs, 40.0) ** 0.25
        envelope += 0.08 * np.exp(-0.5 * ((freqs - 900.0) / 500.0) ** 2)
    elif profile == "traffic_heavy":
        envelope = 1.2 / np.maximum(freqs, 20.0) ** 0.45
        envelope += 0.25 * np.exp(-0.5 * ((freqs - 180.0) / 120.0) ** 2)
        envelope += 0.12 * np.exp(-0.5 * ((freqs - 700.0) / 300.0) ** 2)
    elif profile == "machinery_heavy":
        envelope = 0.8 / np.maximum(freqs, 30.0) ** 0.2
        envelope += 0.55 * np.exp(-0.5 * ((freqs - 120.0) / 25.0) ** 2)
        envelope += 0.35 * np.exp(-0.5 * ((freqs - 240.0) / 35.0) ** 2)
    else:  # windy
        envelope = 1.8 / np.maximum(freqs, 8.0) ** 0.7
        envelope += 0.05 * np.exp(-0.5 * ((freqs - 1000.0) / 800.0) ** 2)

    envelope[0] = 0.0
    noise = np.fft.irfft(spectrum * envelope, n=sample_count).real
    noise /= max(float(np.std(noise)), 1e-6)
    return noise.astype(np.float32)


def _ambient_noise_for_channel(
    sample_count: int,
    sample_rate_hz: int,
    profile: str,
    noise_std: float,
    ambient_level: float,
    rng: np.random.Generator,
) -> np.ndarray:
    base = rng.normal(0.0, noise_std, size=sample_count).astype(np.float32) if noise_std > 0 else np.zeros(sample_count, dtype=np.float32)
    if profile == "none" or ambient_level <= 0:
        return base
    ambient = _colored_noise(sample_count, sample_rate_hz, profile, rng)
    scale = noise_std if noise_std > 0 else 0.0025
    return base + ambient * np.float32(scale * ambient_level)


def _object_reflection_strength(obj: WorldObjectConfig) -> float:
    type_scale = {
        "box": 1.0,
        "tower": 0.7,
        "cylinder": 0.6,
    }[obj.type]
    return float(obj.reflectivity * type_scale)


def _add_point_echo_reflections(
    scenario: Scenario,
    source_signal: np.ndarray,
    source_positions: np.ndarray,
    mic_position: np.ndarray,
    sample_rate_hz: int,
    speed_of_sound: float,
) -> np.ndarray:
    sample_count = source_signal.shape[0]
    echo = np.zeros(sample_count, dtype=np.float32)
    if scenario.simulation.reflection_model == "none" or scenario.simulation.reflection_gain <= 0 or not scenario.objects:
        return echo

    for obj in scenario.objects:
        obj_center = np.asarray(obj.position_m, dtype=np.float64)
        src_to_obj = np.linalg.norm(source_positions - obj_center[None, :], axis=1)
        obj_to_mic = np.linalg.norm(obj_center[None, :] - mic_position[None, :], axis=1)
        total_path_m = src_to_obj + obj_to_mic
        delay_s = total_path_m / speed_of_sound
        attenuation = (
            scenario.simulation.reflection_gain
            * _object_reflection_strength(obj)
            / np.maximum(total_path_m, 1.0)
        )
        reflected = fractional_delay(source_signal, delay_s, sample_rate_hz) * attenuation.astype(np.float32)
        echo += reflected
    return echo


def _gcc_phat_delay(
    sig: np.ndarray,
    refsig: np.ndarray,
    sample_rate_hz: int,
    max_delay_s: float,
) -> float:
    n = int(2 ** np.ceil(np.log2(len(sig) + len(refsig))))
    sig_fft = np.fft.rfft(sig, n=n)
    ref_fft = np.fft.rfft(refsig, n=n)
    cross = sig_fft * np.conj(ref_fft)
    denom = np.maximum(np.abs(cross), 1e-12)
    phat = cross / denom
    corr = np.fft.irfft(phat, n=n)

    max_shift = min(int(sample_rate_hz * max_delay_s), n // 2)
    corr = np.concatenate((corr[-max_shift:], corr[: max_shift + 1]))
    shift = int(np.argmax(np.abs(corr)) - max_shift)
    return float(shift) / float(sample_rate_hz)


def _gcc_phat_corr(
    sig: np.ndarray,
    refsig: np.ndarray,
    sample_rate_hz: int,
    max_delay_s: float,
) -> tuple[np.ndarray, np.ndarray]:
    n = int(2 ** np.ceil(np.log2(len(sig) + len(refsig))))
    sig_fft = np.fft.rfft(sig, n=n)
    ref_fft = np.fft.rfft(refsig, n=n)
    cross = sig_fft * np.conj(ref_fft)
    denom = np.maximum(np.abs(cross), 1e-12)
    phat = cross / denom
    corr = np.fft.irfft(phat, n=n)
    max_shift = min(int(sample_rate_hz * max_delay_s), n // 2)
    corr = np.concatenate((corr[-max_shift:], corr[: max_shift + 1]))
    lags = np.arange(-max_shift, max_shift + 1, dtype=np.int64)
    return corr.astype(np.float32), lags.astype(np.int64)


def _estimate_bearing_from_audio(
    node_audio: np.ndarray,
    local_mics_xy: np.ndarray,
    sample_rate_hz: int,
    speed_of_sound: float,
    window_size: int,
    hop_size: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    sample_count, channel_count = node_audio.shape
    centers = np.arange(0, sample_count, hop_size, dtype=np.int64)
    est_local = np.zeros((len(centers), 2), dtype=np.float64)
    est_conf = np.zeros(len(centers), dtype=np.float64)
    est_delays_ms = np.zeros((len(centers), channel_count), dtype=np.float64)

    local_mics_xy = local_mics_xy - np.mean(local_mics_xy, axis=0, keepdims=True)
    pseudo_inverse = np.linalg.pinv(local_mics_xy)
    max_baseline_m = float(np.max(np.linalg.norm(local_mics_xy - local_mics_xy[0], axis=1)))
    max_delay_s = max(1.0 / sample_rate_hz, max_baseline_m / speed_of_sound)
    half = window_size // 2
    hann = np.hanning(window_size).astype(np.float32)

    for idx, center in enumerate(centers):
        start = max(0, int(center) - half)
        end = min(sample_count, start + window_size)
        start = max(0, end - window_size)
        window = node_audio[start:end]
        if len(window) < window_size:
            padded = np.zeros((window_size, channel_count), dtype=np.float32)
            padded[: len(window)] = window
            window = padded
        windowed = window * hann[:, None]

        delays_s = np.zeros(channel_count, dtype=np.float64)
        ref = windowed[:, 0]
        for ch in range(1, channel_count):
            delays_s[ch] = _gcc_phat_delay(windowed[:, ch], ref, sample_rate_hz, max_delay_s)

        centered_delay_s = delays_s - np.mean(delays_s)
        raw_local = (-speed_of_sound * centered_delay_s) @ pseudo_inverse.T
        norm = float(np.linalg.norm(raw_local))
        if norm > 1e-9:
            est_local[idx] = raw_local / norm
        est_delays_ms[idx] = centered_delay_s * 1000.0

        pred = raw_local @ local_mics_xy.T
        residual = pred - (-speed_of_sound * centered_delay_s)
        residual_norm = float(np.linalg.norm(residual))
        target_norm = float(np.linalg.norm(-speed_of_sound * centered_delay_s))
        fit_conf = max(0.0, 1.0 - residual_norm / max(target_norm, 1e-6))
        signal_conf = float(np.sqrt(np.mean(windowed[:, 0] ** 2)))
        est_conf[idx] = fit_conf * signal_conf

    conf_scale = max(1e-6, float(np.max(est_conf)))
    est_conf = np.clip(est_conf / conf_scale, 0.0, 1.0)

    est_local_full = np.zeros((sample_count, 2), dtype=np.float64)
    est_conf_full = np.zeros(sample_count, dtype=np.float64)
    est_delays_full = np.zeros((sample_count, channel_count), dtype=np.float64)
    x = centers.astype(np.float64)
    full_x = np.arange(sample_count, dtype=np.float64)
    for axis in range(2):
        est_local_full[:, axis] = np.interp(full_x, x, est_local[:, axis], left=est_local[0, axis], right=est_local[-1, axis])
    est_conf_full[:] = np.interp(full_x, x, est_conf, left=est_conf[0], right=est_conf[-1])
    for ch in range(channel_count):
        est_delays_full[:, ch] = np.interp(
            full_x, x, est_delays_ms[:, ch], left=est_delays_ms[0, ch], right=est_delays_ms[-1, ch]
        )

    est_local_full = _unit_xy(est_local_full)
    return est_local_full.astype(np.float32), est_conf_full.astype(np.float32), est_delays_full.astype(np.float32)


def _estimate_bearing_srp_phat(
    node_audio: np.ndarray,
    local_mics_xy: np.ndarray,
    sample_rate_hz: int,
    speed_of_sound: float,
    window_size: int,
    hop_size: int,
    angle_grid_deg: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    sample_count, channel_count = node_audio.shape
    centers = np.arange(0, sample_count, hop_size, dtype=np.int64)
    if angle_grid_deg is None:
        angle_grid_deg = np.linspace(-180.0, 180.0, 361, dtype=np.float64)
    angle_grid_rad = np.deg2rad(angle_grid_deg)
    directions = np.stack([np.cos(angle_grid_rad), np.sin(angle_grid_rad)], axis=1)

    local_mics_xy = local_mics_xy - np.mean(local_mics_xy, axis=0, keepdims=True)
    max_baseline_m = float(np.max(np.linalg.norm(local_mics_xy[:, None, :] - local_mics_xy[None, :, :], axis=2)))
    max_delay_s = max(1.0 / sample_rate_hz, max_baseline_m / speed_of_sound)
    half = window_size // 2
    hann = np.hanning(window_size).astype(np.float32)
    pairs = [(i, j) for i in range(channel_count) for j in range(i + 1, channel_count)]
    pair_baselines = np.array([local_mics_xy[i] - local_mics_xy[j] for i, j in pairs], dtype=np.float64)

    est_local = np.zeros((len(centers), 2), dtype=np.float64)
    est_conf = np.zeros(len(centers), dtype=np.float64)

    for idx, center in enumerate(centers):
        start = max(0, int(center) - half)
        end = min(sample_count, start + window_size)
        start = max(0, end - window_size)
        window = node_audio[start:end]
        if len(window) < window_size:
            padded = np.zeros((window_size, channel_count), dtype=np.float32)
            padded[: len(window)] = window
            window = padded
        windowed = window * hann[:, None]

        score = np.zeros(len(angle_grid_deg), dtype=np.float64)
        for (i, j), baseline in zip(pairs, pair_baselines):
            corr, lags = _gcc_phat_corr(windowed[:, i], windowed[:, j], sample_rate_hz, max_delay_s)
            pred_delay_s = (directions @ baseline) / speed_of_sound
            pred_shift = np.clip(np.round(pred_delay_s * sample_rate_hz).astype(np.int64), lags[0], lags[-1])
            corr_idx = pred_shift - lags[0]
            score += corr[corr_idx]

        best = int(np.argmax(score))
        est_local[idx] = -directions[best]
        peak = float(score[best])
        baseline = float(np.median(score))
        spread = float(np.std(score))
        est_conf[idx] = max(0.0, (peak - baseline) / max(spread, 1e-6))

    conf_scale = max(1e-6, float(np.percentile(est_conf, 95)))
    est_conf = np.clip(est_conf / conf_scale, 0.0, 1.0)
    x = centers.astype(np.float64)
    full_x = np.arange(sample_count, dtype=np.float64)
    est_local_full = np.zeros((sample_count, 2), dtype=np.float64)
    for axis in range(2):
        est_local_full[:, axis] = np.interp(full_x, x, est_local[:, axis], left=est_local[0, axis], right=est_local[-1, axis])
    est_local_full = _unit_xy(est_local_full)
    est_conf_full = np.interp(full_x, x, est_conf, left=est_conf[0], right=est_conf[-1])
    return est_local_full.astype(np.float32), est_conf_full.astype(np.float32)


def _estimate_bearing_harmonic_beamformer(
    node_audio: np.ndarray,
    local_mics_xy: np.ndarray,
    sample_rate_hz: int,
    speed_of_sound: float,
    fundamental_hz: float,
    harmonics: int,
    window_size: int,
    hop_size: int,
    angle_grid_deg: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    sample_count, channel_count = node_audio.shape
    centers = np.arange(0, sample_count, hop_size, dtype=np.int64)
    if angle_grid_deg is None:
        angle_grid_deg = np.linspace(-180.0, 180.0, 361, dtype=np.float64)
    angle_grid_rad = np.deg2rad(angle_grid_deg)
    directions = np.stack([np.cos(angle_grid_rad), np.sin(angle_grid_rad)], axis=1)
    local_mics_xy = local_mics_xy - np.mean(local_mics_xy, axis=0, keepdims=True)
    half = window_size // 2
    hann = np.hanning(window_size).astype(np.float32)
    freqs = np.fft.rfftfreq(window_size, d=1.0 / sample_rate_hz)

    harmonic_bins: list[tuple[int, float]] = []
    for k in range(1, harmonics + 1):
        target = fundamental_hz * k
        if target >= freqs[-1]:
            break
        bin_idx = int(np.argmin(np.abs(freqs - target)))
        harmonic_bins.append((bin_idx, freqs[bin_idx]))
    if not harmonic_bins:
        raise ValueError("No harmonic bins available for beamformer")

    est_local = np.zeros((len(centers), 2), dtype=np.float64)
    est_conf = np.zeros(len(centers), dtype=np.float64)

    for idx, center in enumerate(centers):
        start = max(0, int(center) - half)
        end = min(sample_count, start + window_size)
        start = max(0, end - window_size)
        window = node_audio[start:end]
        if len(window) < window_size:
            padded = np.zeros((window_size, channel_count), dtype=np.float32)
            padded[: len(window)] = window
            window = padded
        windowed = window * hann[:, None]
        spectrum = np.fft.rfft(windowed, axis=0)

        score = np.zeros(len(angle_grid_deg), dtype=np.float64)
        for bin_idx, freq_hz in harmonic_bins:
            X = spectrum[bin_idx]
            for angle_idx, direction in enumerate(directions):
                tau = -(local_mics_xy @ direction) / speed_of_sound
                steering = np.exp(-1j * 2.0 * np.pi * freq_hz * tau)
                beam = np.vdot(steering, X)
                score[angle_idx] += np.abs(beam) ** 2

        best = int(np.argmax(score))
        est_local[idx] = -directions[best]
        peak = float(score[best])
        median = float(np.median(score))
        spread = float(np.std(score))
        est_conf[idx] = max(0.0, (peak - median) / max(spread, 1e-6))

    conf_scale = max(1e-6, float(np.percentile(est_conf, 95)))
    est_conf = np.clip(est_conf / conf_scale, 0.0, 1.0)
    x = centers.astype(np.float64)
    full_x = np.arange(sample_count, dtype=np.float64)
    est_local_full = np.zeros((sample_count, 2), dtype=np.float64)
    for axis in range(2):
        est_local_full[:, axis] = np.interp(full_x, x, est_local[:, axis], left=est_local[0, axis], right=est_local[-1, axis])
    est_local_full = _unit_xy(est_local_full)
    est_conf_full = np.interp(full_x, x, est_conf, left=est_conf[0], right=est_conf[-1])
    return est_local_full.astype(np.float32), est_conf_full.astype(np.float32)


def _estimate_bearing_harmonic_music(
    node_audio: np.ndarray,
    local_mics_xy: np.ndarray,
    sample_rate_hz: int,
    speed_of_sound: float,
    fundamental_hz: float,
    harmonics: int,
    window_size: int,
    hop_size: int,
    angle_grid_deg: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    sample_count, channel_count = node_audio.shape
    centers = np.arange(0, sample_count, hop_size, dtype=np.int64)
    if angle_grid_deg is None:
        angle_grid_deg = np.linspace(-180.0, 180.0, 361, dtype=np.float64)
    angle_grid_rad = np.deg2rad(angle_grid_deg)
    directions = np.stack([np.cos(angle_grid_rad), np.sin(angle_grid_rad)], axis=1)
    local_mics_xy = local_mics_xy - np.mean(local_mics_xy, axis=0, keepdims=True)
    half = window_size // 2
    hann = np.hanning(window_size).astype(np.float32)
    freqs = np.fft.rfftfreq(window_size, d=1.0 / sample_rate_hz)

    harmonic_bins: list[tuple[int, float]] = []
    for k in range(1, harmonics + 1):
        target = fundamental_hz * k
        if target >= freqs[-1]:
            break
        bin_idx = int(np.argmin(np.abs(freqs - target)))
        harmonic_bins.append((bin_idx, freqs[bin_idx]))
    if not harmonic_bins:
        raise ValueError("No harmonic bins available for MUSIC")

    est_local = np.zeros((len(centers), 2), dtype=np.float64)
    est_conf = np.zeros(len(centers), dtype=np.float64)

    for idx, center in enumerate(centers):
        start = max(0, int(center) - half)
        end = min(sample_count, start + window_size)
        start = max(0, end - window_size)
        window = node_audio[start:end]
        if len(window) < window_size:
            padded = np.zeros((window_size, channel_count), dtype=np.float32)
            padded[: len(window)] = window
            window = padded
        windowed = window * hann[:, None]
        spectrum = np.fft.rfft(windowed, axis=0)

        score = np.zeros(len(angle_grid_deg), dtype=np.float64)
        for bin_idx, freq_hz in harmonic_bins:
            X = spectrum[bin_idx][:, None]
            covariance = X @ X.conj().T
            covariance += 1e-6 * np.eye(channel_count, dtype=np.complex128)
            eigenvals, eigenvecs = np.linalg.eigh(covariance)
            noise_subspace = eigenvecs[:, :-1]
            if noise_subspace.size == 0:
                continue
            proj = noise_subspace @ noise_subspace.conj().T
            for angle_idx, direction in enumerate(directions):
                tau = -(local_mics_xy @ direction) / speed_of_sound
                steering = np.exp(-1j * 2.0 * np.pi * freq_hz * tau)[:, None]
                denom = np.real((steering.conj().T @ proj @ steering)[0, 0])
                score[angle_idx] += 1.0 / max(float(denom), 1e-9)

        best = int(np.argmax(score))
        est_local[idx] = directions[best]
        peak = float(score[best])
        median = float(np.median(score))
        spread = float(np.std(score))
        est_conf[idx] = max(0.0, (peak - median) / max(spread, 1e-6))

    conf_scale = max(1e-6, float(np.percentile(est_conf, 95)))
    est_conf = np.clip(est_conf / conf_scale, 0.0, 1.0)
    x = centers.astype(np.float64)
    full_x = np.arange(sample_count, dtype=np.float64)
    est_local_full = np.zeros((sample_count, 2), dtype=np.float64)
    for axis in range(2):
        est_local_full[:, axis] = np.interp(full_x, x, est_local[:, axis], left=est_local[0, axis], right=est_local[-1, axis])
    est_local_full = _unit_xy(est_local_full)
    est_conf_full = np.interp(full_x, x, est_conf, left=est_conf[0], right=est_conf[-1])
    return est_local_full.astype(np.float32), est_conf_full.astype(np.float32)


def _unit_sphere_grid(
    azimuth_step_deg: float = 5.0,
    elevation_step_deg: float = 5.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    az_deg = np.arange(-180.0, 180.0 + azimuth_step_deg, azimuth_step_deg, dtype=np.float64)
    el_deg = np.arange(-85.0, 85.0 + elevation_step_deg, elevation_step_deg, dtype=np.float64)
    az_rad = np.deg2rad(az_deg)
    el_rad = np.deg2rad(el_deg)
    directions = []
    az_list = []
    el_list = []
    for el_d, el in zip(el_deg, el_rad):
        cos_el = np.cos(el)
        sin_el = np.sin(el)
        for az_d, az in zip(az_deg, az_rad):
            directions.append([cos_el * np.cos(az), cos_el * np.sin(az), sin_el])
            az_list.append(az_d)
            el_list.append(el_d)
    return np.asarray(directions, dtype=np.float64), np.asarray(az_list, dtype=np.float64), np.asarray(el_list, dtype=np.float64)


def _estimate_bearing_harmonic_beamformer_3d(
    node_audio: np.ndarray,
    local_mics_xyz: np.ndarray,
    sample_rate_hz: int,
    speed_of_sound: float,
    fundamental_hz: float,
    harmonics: int,
    window_size: int,
    hop_size: int,
    grid_step_deg: float = 5.0,
    max_harmonic_hz: float = 0.0,
) -> tuple[np.ndarray, np.ndarray]:
    sample_count, channel_count = node_audio.shape
    centers = np.arange(0, sample_count, hop_size, dtype=np.int64)
    local_mics_xyz = local_mics_xyz - np.mean(local_mics_xyz, axis=0, keepdims=True)
    half = window_size // 2
    hann = np.hanning(window_size).astype(np.float32)
    freqs = np.fft.rfftfreq(window_size, d=1.0 / sample_rate_hz)
    directions, _, _ = _unit_sphere_grid(grid_step_deg, grid_step_deg)
    n_dirs = len(directions)

    # Spatial Nyquist: max baseline → max unambiguous frequency
    pairwise = local_mics_xyz[:, None, :] - local_mics_xyz[None, :, :]
    max_baseline = float(np.max(np.linalg.norm(pairwise.reshape(-1, 3), axis=1)))
    spatial_nyquist_hz = speed_of_sound / (2.0 * max_baseline) if max_baseline > 0 else float("inf")

    harmonic_bins: list[tuple[int, float, float]] = []
    for k in range(1, harmonics + 1):
        target = fundamental_hz * k
        if target >= freqs[-1]:
            break
        if max_harmonic_hz > 0 and target > max_harmonic_hz:
            break
        bin_idx = int(np.argmin(np.abs(freqs - target)))
        # Down-weight harmonics above spatial Nyquist
        weight = 1.0 if target <= spatial_nyquist_hz else max(0.1, spatial_nyquist_hz / target)
        harmonic_bins.append((bin_idx, freqs[bin_idx], weight))
    if not harmonic_bins:
        raise ValueError("No harmonic bins available for 3D beamformer")

    # Precompute projection matrix: (n_mics, n_dirs)
    proj = local_mics_xyz @ directions.T  # (n_mics, n_dirs)

    # Precompute steering matrices per harmonic: (n_mics, n_dirs)
    steering_matrices: list[tuple[np.ndarray, int, float]] = []
    for bin_idx, freq_hz, weight in harmonic_bins:
        phase = 2.0 * np.pi * freq_hz / speed_of_sound
        steer = np.exp(1j * phase * proj)  # (n_mics, n_dirs)
        steering_matrices.append((steer, bin_idx, weight))

    est_local = np.zeros((len(centers), 3), dtype=np.float64)
    est_conf = np.zeros(len(centers), dtype=np.float64)

    for idx, center in enumerate(centers):
        start = max(0, int(center) - half)
        end = min(sample_count, start + window_size)
        start = max(0, end - window_size)
        window = node_audio[start:end]
        if len(window) < window_size:
            padded = np.zeros((window_size, channel_count), dtype=np.float32)
            padded[: len(window)] = window
            window = padded
        windowed = window * hann[:, None]
        spectrum = np.fft.rfft(windowed, axis=0)

        score = np.zeros(n_dirs, dtype=np.float64)
        for steer, bin_idx, weight in steering_matrices:
            X = spectrum[bin_idx]  # (n_mics,)
            # Vectorized: beam power for all directions at once
            beam = np.conj(steer).T @ X  # (n_dirs,)
            score += weight * np.abs(beam) ** 2

        best = int(np.argmax(score))
        est_local[idx] = directions[best]
        peak = float(score[best])
        median = float(np.median(score))
        spread = float(np.std(score))
        est_conf[idx] = max(0.0, (peak - median) / max(spread, 1e-6))

    conf_scale = max(1e-6, float(np.percentile(est_conf, 95)))
    est_conf = np.clip(est_conf / conf_scale, 0.0, 1.0)
    x = centers.astype(np.float64)
    full_x = np.arange(sample_count, dtype=np.float64)
    est_local_full = np.zeros((sample_count, 3), dtype=np.float64)
    for axis in range(3):
        est_local_full[:, axis] = np.interp(full_x, x, est_local[:, axis], left=est_local[0, axis], right=est_local[-1, axis])
    est_local_full = _unit_xyz(est_local_full)
    est_conf_full = np.interp(full_x, x, est_conf, left=est_conf[0], right=est_conf[-1])
    return est_local_full.astype(np.float32), est_conf_full.astype(np.float32)


def _estimate_bearing_srp_phat_3d(
    node_audio: np.ndarray,
    local_mics_xyz: np.ndarray,
    sample_rate_hz: int,
    speed_of_sound: float,
    fundamental_hz: float,
    harmonics: int,
    window_size: int,
    hop_size: int,
    grid_step_deg: float = 5.0,
    max_harmonic_hz: float = 0.0,
) -> tuple[np.ndarray, np.ndarray]:
    """SRP-PHAT 3D: sum GCC-PHAT across all mic pairs, steered to candidate directions.

    Focuses on harmonic frequency bands for drone-specific localization.
    """
    sample_count, channel_count = node_audio.shape
    centers = np.arange(0, sample_count, hop_size, dtype=np.int64)
    local_mics_xyz = local_mics_xyz - np.mean(local_mics_xyz, axis=0, keepdims=True)
    half = window_size // 2
    hann = np.hanning(window_size).astype(np.float32)
    freqs = np.fft.rfftfreq(window_size, d=1.0 / sample_rate_hz)
    directions, _, _ = _unit_sphere_grid(grid_step_deg, grid_step_deg)
    n_dirs = len(directions)

    # Spatial Nyquist for weighting
    pairwise_vecs = local_mics_xyz[:, None, :] - local_mics_xyz[None, :, :]
    max_baseline = float(np.max(np.linalg.norm(pairwise_vecs.reshape(-1, 3), axis=1)))
    spatial_nyquist_hz = speed_of_sound / (2.0 * max_baseline) if max_baseline > 0 else float("inf")

    # Identify harmonic frequency bins and their neighborhoods
    harmonic_bin_set: set[int] = set()
    harmonic_weights: dict[int, float] = {}
    for k in range(1, harmonics + 1):
        target = fundamental_hz * k
        if target >= freqs[-1]:
            break
        if max_harmonic_hz > 0 and target > max_harmonic_hz:
            break
        bin_idx = int(np.argmin(np.abs(freqs - target)))
        weight = 1.0 if target <= spatial_nyquist_hz else max(0.1, spatial_nyquist_hz / target)
        for b in range(max(0, bin_idx - 1), min(len(freqs), bin_idx + 2)):
            harmonic_bin_set.add(b)
            harmonic_weights[b] = max(harmonic_weights.get(b, 0.0), weight)
    harmonic_bins_sorted = sorted(harmonic_bin_set)
    if not harmonic_bins_sorted:
        raise ValueError("No harmonic bins available for SRP-PHAT 3D")

    # Build mic pair list (upper triangle)
    pairs: list[tuple[int, int]] = []
    for i in range(channel_count):
        for j in range(i + 1, channel_count):
            pairs.append((i, j))
    n_pairs = len(pairs)

    # Precompute TDOA for each pair and direction: (n_pairs, n_dirs)
    pair_tdoa = np.zeros((n_pairs, n_dirs), dtype=np.float64)
    for p_idx, (i, j) in enumerate(pairs):
        diff = local_mics_xyz[i] - local_mics_xyz[j]  # (3,)
        pair_tdoa[p_idx] = diff @ directions.T / speed_of_sound  # (n_dirs,)

    est_local = np.zeros((len(centers), 3), dtype=np.float64)
    est_conf = np.zeros(len(centers), dtype=np.float64)

    for idx, center in enumerate(centers):
        start = max(0, int(center) - half)
        end = min(sample_count, start + window_size)
        start = max(0, end - window_size)
        window = node_audio[start:end]
        if len(window) < window_size:
            padded = np.zeros((window_size, channel_count), dtype=np.float32)
            padded[: len(window)] = window
            window = padded
        windowed = window * hann[:, None]
        spectrum = np.fft.rfft(windowed, axis=0)

        # GCC-PHAT cross-spectra for all pairs at harmonic bins
        score = np.zeros(n_dirs, dtype=np.float64)
        for b in harmonic_bins_sorted:
            freq_hz = freqs[b]
            w = harmonic_weights[b]
            for p_idx, (i, j) in enumerate(pairs):
                # GCC-PHAT: cross-spectrum with phase transform
                cross = spectrum[b, i] * np.conj(spectrum[b, j])
                mag = np.abs(cross)
                gcc_phat = cross / max(mag, 1e-12)  # phase-only
                # Steer to each direction
                phase_shift = np.exp(1j * 2.0 * np.pi * freq_hz * pair_tdoa[p_idx])
                score += w * np.real(np.conj(gcc_phat) * phase_shift)

        best = int(np.argmax(score))
        est_local[idx] = directions[best]
        peak = float(score[best])
        median = float(np.median(score))
        spread = float(np.std(score))
        est_conf[idx] = max(0.0, (peak - median) / max(spread, 1e-6))

    conf_scale = max(1e-6, float(np.percentile(est_conf, 95)))
    est_conf = np.clip(est_conf / conf_scale, 0.0, 1.0)
    x = centers.astype(np.float64)
    full_x = np.arange(sample_count, dtype=np.float64)
    est_local_full = np.zeros((sample_count, 3), dtype=np.float64)
    for axis in range(3):
        est_local_full[:, axis] = np.interp(full_x, x, est_local[:, axis], left=est_local[0, axis], right=est_local[-1, axis])
    est_local_full = _unit_xyz(est_local_full)
    est_conf_full = np.interp(full_x, x, est_conf, left=est_conf[0], right=est_conf[-1])
    return est_local_full.astype(np.float32), est_conf_full.astype(np.float32)


@dataclass
class NodeSimulation:
    node_id: str
    node_position_m: np.ndarray
    microphone_world_positions_m: np.ndarray
    audio: np.ndarray
    distances_m: np.ndarray
    delays_ms: np.ndarray
    estimated_delays_ms: np.ndarray
    strength: np.ndarray
    rms: np.ndarray
    estimated_range_m: np.ndarray
    true_bearing_local_xyz: np.ndarray
    true_bearing_local_xy: np.ndarray
    true_bearing_world_xy: np.ndarray
    true_bearing_world_xyz: np.ndarray
    true_bearing_angle_deg: np.ndarray
    true_elevation_deg: np.ndarray
    bearing_local_xyz: np.ndarray
    bearing_local_xy: np.ndarray
    bearing_world_xy: np.ndarray
    bearing_world_xyz: np.ndarray
    bearing_angle_deg: np.ndarray
    bearing_elevation_deg: np.ndarray
    bearing_confidence: np.ndarray
    bearing_error_deg: np.ndarray
    bearing_error_3d_deg: np.ndarray


@dataclass
class SimulationState:
    scenario: Scenario
    sample_rate_hz: int
    duration_s: float
    timeline_s: np.ndarray
    source_signal: np.ndarray
    source_positions: np.ndarray
    nodes: list[NodeSimulation]
    fused_estimate_xy: np.ndarray
    fused_estimate_xyz: np.ndarray
    fused_estimate_confidence: np.ndarray
    fused_estimate_error_m: np.ndarray


def _smooth_scalar(values: np.ndarray, window_len: int) -> np.ndarray:
    if window_len <= 1:
        return values.astype(np.float32)
    kernel = np.ones(window_len, dtype=np.float64) / float(window_len)
    smoothed = np.convolve(values.astype(np.float64), kernel, mode="same")
    return smoothed.astype(np.float32)


def _estimate_range_from_rms(node_audio: np.ndarray, source_signal_rms: float) -> np.ndarray:
    instantaneous_rms = np.sqrt(np.mean(node_audio**2, axis=1))
    smoothed_rms = _smooth_scalar(instantaneous_rms, 1024)
    est_range = source_signal_rms / np.maximum(smoothed_rms, 1e-5)
    return np.clip(est_range, 1.0, 5000.0).astype(np.float32)


def _estimate_position_ekf(
    bearing_world_xyz: np.ndarray,
    bearing_confidence: np.ndarray,
    node_position_m: np.ndarray,
    sample_rate_hz: int,
    estimated_range_rms: np.ndarray,
) -> np.ndarray:
    """Extended Kalman Filter for 3D position tracking from single-node DOA.

    State: [x, y, z, vx, vy, vz] — position and velocity in world frame.
    Measurement: unit direction vector from node to source (3D DOA).
    Uses constant-velocity motion model with DOA-only updates.
    RMS range is used only for initialization.
    """
    dt = 1.0 / sample_rate_hz
    n_samples = bearing_world_xyz.shape[0]
    node_pos = node_position_m.astype(np.float64)

    # State: [x, y, z, vx, vy, vz]
    # Initialize from first confident bearing + RMS range estimate
    init_range = float(np.median(estimated_range_rms[:min(1000, n_samples)]))
    init_dir = bearing_world_xyz[0].astype(np.float64)
    if np.linalg.norm(init_dir) < 1e-6:
        init_dir = np.array([1.0, 0.0, 0.0])
    init_dir = init_dir / np.linalg.norm(init_dir)
    init_pos = node_pos + init_dir * init_range

    x = np.zeros(6, dtype=np.float64)
    x[:3] = init_pos
    x[3:] = 0.0  # assume stationary start

    # Covariance
    P = np.diag([500.0, 500.0, 500.0, 50.0, 50.0, 50.0])

    # Process noise: allows ~20 m/s² acceleration
    q_pos = 0.5 * dt**2 * 20.0
    q_vel = dt * 20.0
    Q = np.diag([q_pos**2, q_pos**2, q_pos**2, q_vel**2, q_vel**2, q_vel**2])

    # Measurement noise (angular): ~5° → in unit-vector space
    R_base = np.eye(3, dtype=np.float64) * (np.deg2rad(5.0))**2

    # State transition matrix (constant velocity)
    F = np.eye(6, dtype=np.float64)
    F[0, 3] = dt
    F[1, 4] = dt
    F[2, 5] = dt

    # Subsample: run EKF at ~100 Hz max (every N samples)
    step = max(1, sample_rate_hz // 100)
    estimates = np.zeros((n_samples, 3), dtype=np.float64)
    last_est = x[:3].copy()

    for i in range(0, n_samples, step):
        # Predict (accumulated dt for step size)
        actual_dt = dt * step
        F[0, 3] = actual_dt
        F[1, 4] = actual_dt
        F[2, 5] = actual_dt
        Q_scaled = Q * (actual_dt / dt)
        x = F @ x
        P = F @ P @ F.T + Q_scaled

        # Update with DOA measurement
        meas_dir = bearing_world_xyz[i].astype(np.float64)
        conf = float(bearing_confidence[i])
        if np.linalg.norm(meas_dir) < 1e-6 or conf < 0.05:
            last_est = x[:3].copy()
            end_idx = min(i + step, n_samples)
            estimates[i:end_idx] = last_est
            continue

        meas_dir = meas_dir / np.linalg.norm(meas_dir)

        # Predicted measurement: direction from node to predicted position
        rel = x[:3] - node_pos
        r = np.linalg.norm(rel)
        if r < 1e-3:
            last_est = x[:3].copy()
            end_idx = min(i + step, n_samples)
            estimates[i:end_idx] = last_est
            continue
        pred_dir = rel / r

        # Jacobian of h(x) = (x[:3] - node_pos) / ||x[:3] - node_pos||
        # dh/dx = (I - pred_dir @ pred_dir.T) / r
        H_pos = (np.eye(3) - np.outer(pred_dir, pred_dir)) / r
        H = np.zeros((3, 6), dtype=np.float64)
        H[:, :3] = H_pos

        # Innovation
        innovation = meas_dir - pred_dir

        # Adaptive R based on confidence
        R = R_base / max(conf, 0.1)

        S = H @ P @ H.T + R
        try:
            K = P @ H.T @ np.linalg.inv(S)
        except np.linalg.LinAlgError:
            last_est = x[:3].copy()
            end_idx = min(i + step, n_samples)
            estimates[i:end_idx] = last_est
            continue

        x = x + K @ innovation
        P = (np.eye(6) - K @ H) @ P

        last_est = x[:3].copy()
        end_idx = min(i + step, n_samples)
        estimates[i:end_idx] = last_est

    return estimates.astype(np.float32)


def _estimate_altitude_from_ranges(
    fused_xy: np.ndarray,
    nodes: list[NodeSimulation],
    frame_index: int,
) -> float:
    candidate_z: list[float] = []
    candidate_w: list[float] = []
    for node in nodes:
        conf = float(node.bearing_confidence[frame_index])
        if conf <= 0.05:
            continue
        est_range = float(node.estimated_range_m[frame_index])
        node_xy = node.node_position_m[:2]
        node_z = float(node.node_position_m[2])
        horiz = float(np.linalg.norm(fused_xy - node_xy))
        if est_range <= horiz:
            continue
        z_delta = float(np.sqrt(max(est_range**2 - horiz**2, 0.0)))
        z_low = node_z - z_delta
        z_high = node_z + z_delta
        for z in (z_low, z_high):
            if 0.0 <= z <= 180.0:
                candidate_z.append(z)
                candidate_w.append(conf)

    if not candidate_z:
        return float(np.mean([node.node_position_m[2] for node in nodes]))

    candidates = np.asarray(candidate_z, dtype=np.float64)
    weights = np.asarray(candidate_w, dtype=np.float64)
    best_z = float(candidates[0])
    best_score = float("inf")
    for test_z in candidates:
        score = float(np.sum(weights * np.abs(candidates - test_z)))
        if score < best_score:
            best_score = score
            best_z = float(test_z)
    return best_z


def _unit_xyz(vectors_xyz: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(vectors_xyz, axis=1, keepdims=True)
    safe = np.where(norms > 1e-9, norms, 1.0)
    unit = vectors_xyz / safe
    unit[norms[:, 0] <= 1e-9] = 0.0
    return unit.astype(np.float32)


def simulate_scenario(scenario: Scenario) -> SimulationState:
    sample_rate_hz = scenario.simulation.sample_rate_hz
    duration_s = scenario.simulation.duration_s
    speed_of_sound = scenario.simulation.speed_of_sound_m_s
    sample_count = int(sample_rate_hz * duration_s)
    timeline_s = np.arange(sample_count, dtype=np.float64) / sample_rate_hz

    source_signal = generate_source_signal(scenario.source.signal, sample_rate_hz, duration_s)
    source_signal_rms = float(np.sqrt(np.mean(source_signal**2)))
    source_positions = sample_trajectory(scenario.source.trajectory, sample_rate_hz, duration_s)

    rng = np.random.default_rng(7)
    nodes: list[NodeSimulation] = []
    node_positions_xy: list[np.ndarray] = []
    est_bearing_world_xy: list[np.ndarray] = []
    est_bearing_confidence: list[np.ndarray] = []
    est_ranges_m: list[np.ndarray] = []

    for node in scenario.nodes:
        mic_positions = resolve_microphone_world_positions(node)
        local_mics = np.asarray(node.microphones_m, dtype=np.float64)
        channel_count = mic_positions.shape[0]
        node_clock_offset_s = rng.normal(0.0, scenario.simulation.node_clock_offset_std_ms / 1000.0)
        mic_time_offset_s = rng.normal(0.0, scenario.simulation.mic_time_offset_std_ms / 1000.0, size=channel_count)
        mic_phase_offset_s = rng.normal(
            0.0,
            scenario.simulation.mic_phase_mismatch_deg / 360.0 / scenario.source.signal.fundamental_hz,
            size=channel_count,
        )
        mic_gain_db = rng.normal(0.0, scenario.simulation.mic_gain_std_db, size=channel_count)
        mic_gain = np.power(10.0, mic_gain_db / 20.0).astype(np.float32)
        node_audio = np.zeros((sample_count, channel_count), dtype=np.float32)
        channel_distances = np.zeros((sample_count, channel_count), dtype=np.float32)
        channel_delays_ms = np.zeros((sample_count, channel_count), dtype=np.float32)
        channel_strength = np.zeros((sample_count, channel_count), dtype=np.float32)

        for channel_idx in range(channel_count):
            mic_position = mic_positions[channel_idx][None, :]
            distances = np.linalg.norm(source_positions - mic_position, axis=1) + 1e-6
            delays_ms = distances / speed_of_sound * 1000.0
            strength = 1.0 / distances
            total_delay_s = (
                delays_ms / 1000.0
                + node_clock_offset_s
                + mic_time_offset_s[channel_idx]
                + mic_phase_offset_s[channel_idx]
            )
            delayed = fractional_delay(source_signal, total_delay_s, sample_rate_hz)
            channel_audio = delayed * strength.astype(np.float32) * mic_gain[channel_idx]
            channel_audio = channel_audio + _add_point_echo_reflections(
                scenario,
                source_signal,
                source_positions,
                mic_positions[channel_idx],
                sample_rate_hz,
                speed_of_sound,
            )
            channel_audio = channel_audio + _ambient_noise_for_channel(
                sample_count,
                sample_rate_hz,
                scenario.simulation.ambient_noise_profile,
                scenario.simulation.noise_std,
                scenario.simulation.ambient_noise_level,
                rng,
            )
            node_audio[:, channel_idx] = channel_audio
            channel_distances[:, channel_idx] = distances.astype(np.float32)
            channel_delays_ms[:, channel_idx] = delays_ms.astype(np.float32)
            channel_strength[:, channel_idx] = strength.astype(np.float32)

        rms = np.sqrt(np.mean(node_audio**2, axis=1))
        estimated_range_m = _estimate_range_from_rms(node_audio, source_signal_rms)

        source_rel_world_xy = source_positions[:, :2] - np.asarray(node.position_m[:2], dtype=np.float64)[None, :]
        true_bearing_world_xy = _unit_xy(source_rel_world_xy).astype(np.float32)
        source_rel_world_xyz = source_positions - np.asarray(node.position_m, dtype=np.float64)[None, :]
        true_bearing_world_xyz = _unit_xyz(source_rel_world_xyz)
        true_bearing_angle_deg = _angle_from_xy(true_bearing_world_xy)
        true_elevation_deg = _elevation_from_xyz(true_bearing_world_xyz)
        source_rel_local_xy = rotate_world_points_to_local_xy(source_rel_world_xy, node.yaw_deg)
        true_bearing_local_xy = _unit_xy(source_rel_local_xy).astype(np.float32)
        rotated_local_mics = rotate_local_points_z(local_mics, node.yaw_deg)
        local_rotation_inv = np.linalg.inv(
            np.array(
                [
                    [np.cos(np.deg2rad(node.yaw_deg)), -np.sin(np.deg2rad(node.yaw_deg)), 0.0],
                    [np.sin(np.deg2rad(node.yaw_deg)), np.cos(np.deg2rad(node.yaw_deg)), 0.0],
                    [0.0, 0.0, 1.0],
                ],
                dtype=np.float64,
            )
        )
        true_bearing_local_xyz = _unit_xyz(source_rel_world_xyz @ local_rotation_inv.T)

        bearing_local_xyz = np.zeros((sample_count, 3), dtype=np.float32)
        bearing_local_xy = np.zeros((sample_count, 2), dtype=np.float32)
        bearing_world_xy = np.zeros((sample_count, 2), dtype=np.float32)
        bearing_world_xyz = np.zeros((sample_count, 3), dtype=np.float32)
        bearing_angle_deg = np.zeros(sample_count, dtype=np.float32)
        bearing_elevation_deg = np.zeros(sample_count, dtype=np.float32)
        bearing_confidence = np.zeros(sample_count, dtype=np.float32)
        bearing_error_deg = np.zeros(sample_count, dtype=np.float32)
        bearing_error_3d_deg = np.zeros(sample_count, dtype=np.float32)
        estimated_delays_ms = np.zeros((sample_count, channel_count), dtype=np.float32)

        if channel_count >= 4:
            array_xy = local_mics[:, :2]
            method = scenario.simulation.bearing_method
            if method in ("harmonic_beamformer_3d", "srp_phat_3d"):
                estimator = (
                    _estimate_bearing_harmonic_beamformer_3d
                    if method == "harmonic_beamformer_3d"
                    else _estimate_bearing_srp_phat_3d
                )
                unit_local_xyz, bearing_confidence = estimator(
                    node_audio,
                    local_mics,
                    sample_rate_hz,
                    speed_of_sound,
                    scenario.source.signal.fundamental_hz,
                    scenario.source.signal.harmonics,
                    scenario.simulation.gcc_window_size,
                    scenario.simulation.gcc_hop_size,
                    grid_step_deg=scenario.simulation.doa_grid_step_deg,
                    max_harmonic_hz=scenario.simulation.doa_max_harmonic_hz,
                )
                smooth_window = max(3, int(0.08 * sample_rate_hz))
                unit_local_xyz_xy, bearing_confidence = _smooth_unit_vectors(unit_local_xyz[:, :2], bearing_confidence, smooth_window)
                unit_local_xyz[:, :2] = unit_local_xyz_xy
                unit_local_xyz = _unit_xyz(unit_local_xyz)
                bearing_local_xyz = unit_local_xyz.astype(np.float32)
                bearing_local_xy = _unit_xy(unit_local_xyz[:, :2]).astype(np.float32)

                yaw_rad = np.deg2rad(node.yaw_deg)
                rotation_3d = np.array(
                    [
                        [np.cos(yaw_rad), -np.sin(yaw_rad), 0.0],
                        [np.sin(yaw_rad), np.cos(yaw_rad), 0.0],
                        [0.0, 0.0, 1.0],
                    ],
                    dtype=np.float64,
                )
                world_vec = unit_local_xyz @ rotation_3d.T
                bearing_world_xyz = _unit_xyz(world_vec)
                bearing_world_xy = _unit_xy(bearing_world_xyz[:, :2]).astype(np.float32)
                bearing_angle_deg = _angle_from_xy(bearing_world_xy)
                bearing_elevation_deg = _elevation_from_xyz(bearing_world_xyz)
                bearing_error_deg = _angle_error_deg(bearing_angle_deg, true_bearing_angle_deg)
                bearing_error_3d_deg = _angular_error_xyz_deg(bearing_world_xyz, true_bearing_world_xyz)
            elif method == "gcc_phat":
                unit_local, bearing_confidence, estimated_delays_ms = _estimate_bearing_from_audio(
                    node_audio,
                    array_xy,
                    sample_rate_hz,
                    speed_of_sound,
                    scenario.simulation.gcc_window_size,
                    scenario.simulation.gcc_hop_size,
                )
            elif method == "srp_phat":
                unit_local, bearing_confidence = _estimate_bearing_srp_phat(
                    node_audio,
                    array_xy,
                    sample_rate_hz,
                    speed_of_sound,
                    scenario.simulation.gcc_window_size,
                    scenario.simulation.gcc_hop_size,
                )
            elif method == "harmonic_music":
                unit_local, bearing_confidence = _estimate_bearing_harmonic_music(
                    node_audio,
                    array_xy,
                    sample_rate_hz,
                    speed_of_sound,
                    scenario.source.signal.fundamental_hz,
                    scenario.source.signal.harmonics,
                    scenario.simulation.gcc_window_size,
                    scenario.simulation.gcc_hop_size,
                )
            else:
                unit_local, bearing_confidence = _estimate_bearing_harmonic_beamformer(
                    node_audio,
                    array_xy,
                    sample_rate_hz,
                    speed_of_sound,
                    scenario.source.signal.fundamental_hz,
                    scenario.source.signal.harmonics,
                    scenario.simulation.gcc_window_size,
                    scenario.simulation.gcc_hop_size,
                )
            smooth_window = max(3, int(0.08 * sample_rate_hz))
            if method not in ("harmonic_beamformer_3d", "srp_phat_3d"):
                unit_local, bearing_confidence = _smooth_unit_vectors(unit_local, bearing_confidence, smooth_window)
                bearing_local_xy = unit_local.astype(np.float32)
                bearing_local_xyz[:, :2] = bearing_local_xy

                yaw_rad = np.deg2rad(node.yaw_deg)
                rotation_2d = np.array(
                    [
                        [np.cos(yaw_rad), -np.sin(yaw_rad)],
                        [np.sin(yaw_rad), np.cos(yaw_rad)],
                    ],
                    dtype=np.float64,
                )
                world_vec = unit_local @ rotation_2d.T
                unit_world = _unit_xy(world_vec)
                bearing_world_xy = unit_world.astype(np.float32)
                bearing_world_xyz[:, :2] = bearing_world_xy
                bearing_angle_deg = _angle_from_xy(unit_world)
                bearing_elevation_deg = np.zeros(sample_count, dtype=np.float32)
                bearing_error_deg = _angle_error_deg(bearing_angle_deg, true_bearing_angle_deg)
                bearing_error_3d_deg = _angular_error_xyz_deg(bearing_world_xyz, true_bearing_world_xyz)

        node_positions_xy.append(np.asarray(node.position_m[:2], dtype=np.float64))
        est_bearing_world_xy.append(bearing_world_xy.astype(np.float64))
        est_bearing_confidence.append(bearing_confidence.astype(np.float64))
        est_ranges_m.append(estimated_range_m.astype(np.float64))

        nodes.append(
            NodeSimulation(
                node_id=node.id,
                node_position_m=np.asarray(node.position_m, dtype=np.float64),
                microphone_world_positions_m=mic_positions,
                audio=node_audio,
                distances_m=channel_distances,
                delays_ms=channel_delays_ms,
                estimated_delays_ms=estimated_delays_ms,
                strength=channel_strength,
                rms=rms.astype(np.float32),
                estimated_range_m=estimated_range_m,
                true_bearing_local_xyz=true_bearing_local_xyz,
                true_bearing_local_xy=true_bearing_local_xy,
                true_bearing_world_xy=true_bearing_world_xy,
                true_bearing_world_xyz=true_bearing_world_xyz,
                true_bearing_angle_deg=true_bearing_angle_deg,
                true_elevation_deg=true_elevation_deg,
                bearing_local_xyz=bearing_local_xyz,
                bearing_local_xy=bearing_local_xy,
                bearing_world_xy=bearing_world_xy,
                bearing_world_xyz=bearing_world_xyz,
                bearing_angle_deg=bearing_angle_deg,
                bearing_elevation_deg=bearing_elevation_deg,
                bearing_confidence=bearing_confidence,
                bearing_error_deg=bearing_error_deg,
                bearing_error_3d_deg=bearing_error_3d_deg,
            )
        )

    node_positions_xy_arr = np.asarray(node_positions_xy, dtype=np.float64)
    est_bearing_world_xy_arr = np.stack(est_bearing_world_xy, axis=1)
    est_bearing_confidence_arr = np.stack(est_bearing_confidence, axis=1)
    est_ranges_m_arr = np.stack(est_ranges_m, axis=1)
    if scenario.simulation.fusion_method == "spatial_likelihood":
        fused_estimate_xy, fused_estimate_confidence = _fuse_spatial_likelihood(
            node_positions_xy_arr,
            est_bearing_world_xy_arr,
            est_bearing_confidence_arr,
            est_ranges_m_arr,
            scenario.world.width_m,
            scenario.world.height_m,
            scenario.simulation.fusion_grid_resolution_m,
            scenario.simulation.fusion_bearing_sigma_deg,
            scenario.simulation.fusion_range_sigma_fraction,
            scenario.simulation.fusion_subset_k,
            scenario.simulation.fusion_min_angle_sep_deg,
            max(scenario.simulation.gcc_hop_size, 512),
        )
    else:
        fused_estimate_xy, fused_estimate_confidence = _fuse_bearing_lines_robust(
            node_positions_xy_arr,
            est_bearing_world_xy_arr,
            est_bearing_confidence_arr,
            scenario.world.width_m,
            scenario.world.height_m,
        )
    fused_estimate_xyz = np.full((sample_count, 3), np.nan, dtype=np.float32)
    fused_estimate_xyz[:, :2] = fused_estimate_xy
    for frame_idx in range(sample_count):
        if np.isnan(fused_estimate_xy[frame_idx, 0]):
            continue
        fused_estimate_xyz[frame_idx, 2] = np.float32(_estimate_altitude_from_ranges(fused_estimate_xy[frame_idx], nodes, frame_idx))
    fused_estimate_error_m = np.linalg.norm(fused_estimate_xyz - source_positions.astype(np.float32), axis=1).astype(np.float32)

    for node in nodes:
        if scenario.simulation.bearing_method not in ("harmonic_beamformer_3d", "srp_phat_3d"):
            est_rel_xyz = fused_estimate_xyz.astype(np.float64) - node.node_position_m[None, :]
            est_rel_xyz[np.isnan(est_rel_xyz).any(axis=1)] = 0.0
            node.bearing_world_xyz[:] = _unit_xyz(est_rel_xyz)

    return SimulationState(
        scenario=scenario,
        sample_rate_hz=sample_rate_hz,
        duration_s=duration_s,
        timeline_s=timeline_s,
        source_signal=source_signal,
        source_positions=source_positions,
        nodes=nodes,
        fused_estimate_xy=fused_estimate_xy,
        fused_estimate_xyz=fused_estimate_xyz,
        fused_estimate_confidence=fused_estimate_confidence,
        fused_estimate_error_m=fused_estimate_error_m,
    )
