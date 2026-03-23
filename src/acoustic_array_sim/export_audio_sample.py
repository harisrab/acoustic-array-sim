from __future__ import annotations

import argparse
import wave
from pathlib import Path

import numpy as np

from acoustic_array_sim.scenario import load_scenario
from acoustic_array_sim.signal import generate_source_signal


def write_wav(path: Path, signal: np.ndarray, sample_rate_hz: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = np.clip(signal, -1.0, 1.0)
    pcm = (pcm * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate_hz)
        wav_file.writeframes(pcm.tobytes())


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("scenario", nargs="?", default=str(Path(__file__).resolve().parents[2] / "examples" / "basic_scenario.json"))
    parser.add_argument("--output", default=str(Path(__file__).resolve().parents[2] / "output" / "samples" / "drone_like_source.wav"))
    args = parser.parse_args()

    scenario = load_scenario(args.scenario)
    signal = generate_source_signal(
        scenario.source.signal,
        scenario.simulation.sample_rate_hz,
        scenario.simulation.duration_s,
    )
    write_wav(Path(args.output), signal, scenario.simulation.sample_rate_hz)
    print(Path(args.output))


if __name__ == "__main__":
    main()
