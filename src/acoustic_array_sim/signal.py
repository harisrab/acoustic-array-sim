from __future__ import annotations

import numpy as np

from .models import SignalConfig


def _harmonic_stack(config: SignalConfig, t: np.ndarray) -> np.ndarray:
    signal = np.zeros_like(t)
    for harmonic_idx in range(1, config.harmonics + 1):
        amplitude = 1.0 / harmonic_idx
        signal += amplitude * np.sin(2.0 * np.pi * config.fundamental_hz * harmonic_idx * t)
    return signal


def _band_limited_noise(config: SignalConfig, sample_rate_hz: int, duration_s: float, rng: np.random.Generator) -> np.ndarray:
    sample_count = int(sample_rate_hz * duration_s)
    freqs = np.fft.rfftfreq(sample_count, d=1.0 / sample_rate_hz)
    spectrum = np.zeros(len(freqs), dtype=np.complex128)

    half_width = config.band_width_hz / 2.0
    sigma = max(1.0, half_width / 2.355)
    envelope = np.exp(-0.5 * ((freqs - config.band_center_hz) / sigma) ** 2)
    random_phase = rng.uniform(0.0, 2.0 * np.pi, size=len(freqs))
    random_mag = rng.normal(0.0, 1.0, size=len(freqs))
    spectrum = envelope * random_mag * np.exp(1j * random_phase)
    noise = np.fft.irfft(spectrum, n=sample_count)
    return noise.astype(np.float64)


def generate_source_signal(config: SignalConfig, sample_rate_hz: int, duration_s: float) -> np.ndarray:
    t = np.arange(int(sample_rate_hz * duration_s), dtype=np.float64) / sample_rate_hz
    if config.kind == "harmonic_tone":
        signal = _harmonic_stack(config, t)
    else:
        rng = np.random.default_rng(17)
        tonal = _harmonic_stack(config, t)
        broadband = _band_limited_noise(config, sample_rate_hz, duration_s, rng)
        modulation = 1.0 + config.amplitude_mod_depth * np.sin(2.0 * np.pi * config.amplitude_mod_hz * t)
        signal = ((1.0 - config.broadband_mix) * tonal + config.broadband_mix * broadband) * modulation
    peak = np.max(np.abs(signal))
    return (signal / peak).astype(np.float32) if peak > 0 else signal.astype(np.float32)
