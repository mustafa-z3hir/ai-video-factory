"""Generate 100% copyright-free dark cinematic ambient music and transition SFX."""
import wave
from pathlib import Path
import numpy as np


def save_wav_stereo(output_path: Path, stereo: np.ndarray, sample_rate: int = 44100) -> None:
    peak = np.max(np.abs(stereo))
    if peak > 0:
        stereo = stereo / peak * 0.72
    pcm = (stereo * 32767).astype(np.int16)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(output_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())


def generate_dark_ambient(output_path: Path, duration_sec: int = 60, sample_rate: int = 44100):
    t = np.linspace(0, duration_sec, int(sample_rate * duration_sec), endpoint=False)

    lfo1 = 0.5 + 0.5 * np.sin(2 * np.pi * 0.08 * t)
    lfo2 = 0.5 + 0.5 * np.sin(2 * np.pi * 0.05 * t + 1.2)
    lfo3 = 0.5 + 0.5 * np.sin(2 * np.pi * 0.11 * t + 2.4)

    drone = (
        0.38 * np.sin(2 * np.pi * 73.42 * t) * (0.7 + 0.3 * lfo1)
        + 0.25 * np.sin(2 * np.pi * 110.00 * t) * (0.6 + 0.4 * lfo2)
        + 0.16 * np.sin(2 * np.pi * 146.83 * t) * (0.5 + 0.5 * lfo1)
        + 0.11 * np.sin(2 * np.pi * 174.61 * t) * (0.3 + 0.7 * lfo3)
        + 0.07 * np.sin(2 * np.pi * 220.00 * t) * (0.2 + 0.8 * lfo2)
        + 0.03 * np.sin(2 * np.pi * 261.63 * t) * lfo3
    )

    left = drone + 0.08 * np.sin(2 * np.pi * 73.80 * t) * lfo2
    right = drone + 0.08 * np.sin(2 * np.pi * 73.05 * t) * lfo1

    fade_samples = int(sample_rate * 2.5)
    fade_in = np.linspace(0.0, 1.0, fade_samples)
    fade_out = np.linspace(1.0, 0.0, fade_samples)
    left[:fade_samples] *= fade_in
    right[:fade_samples] *= fade_in
    left[-fade_samples:] *= fade_out
    right[-fade_samples:] *= fade_out

    save_wav_stereo(output_path, np.stack([left, right], axis=1), sample_rate)
    print(f"Generated ambient track: {output_path}")


def generate_whoosh_boom(output_path: Path, duration_sec: float = 0.55, sample_rate: int = 44100):
    """Generate a subtle, punchy cinematic sub-bass boom + soft air whoosh."""
    n = int(sample_rate * duration_sec)
    t = np.linspace(0, duration_sec, n, endpoint=False)

    # Pitch-dropping sub-bass impact (95 Hz -> 36 Hz)
    freq = 36.0 + 59.0 * np.exp(-t * 9.0)
    phase = 2 * np.pi * np.cumsum(freq) / sample_rate
    sub = np.sin(phase) * np.exp(-t * 6.5)

    # Soft filtered air whoosh (moving average low-pass on noise)
    rng = np.random.default_rng(42)
    noise = rng.normal(0, 1, n)
    kernel = np.ones(45) / 45.0
    whoosh = np.convolve(noise, kernel, mode="same")
    env = np.sin(np.pi * np.clip(t / 0.30, 0, 1)) ** 1.5
    whoosh = whoosh * env * 0.45

    mix = 0.78 * sub + 0.35 * whoosh
    # Smooth 8ms attack to avoid clicks
    att = int(sample_rate * 0.008)
    mix[:att] *= np.linspace(0, 1, att)

    stereo = np.stack([mix, mix], axis=1)
    save_wav_stereo(output_path, stereo, sample_rate)
    print(f"Generated transition SFX: {output_path}")


if __name__ == "__main__":
    root = Path(__file__).parent
    generate_dark_ambient(root / "assets" / "music" / "dark_mystery_ambient.wav", duration_sec=60)
    generate_whoosh_boom(root / "assets" / "sfx" / "whoosh_boom.wav")
