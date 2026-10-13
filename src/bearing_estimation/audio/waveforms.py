"""Source-waveform loading and controlled additive noise."""

from __future__ import annotations
from pathlib import Path
import numpy as np
from scipy.signal import resample_poly
import soundfile as sf


def load_mono(path: Path, sample_rate_hz: int) -> np.ndarray:
    (audio, native_rate) = sf.read(path, dtype="float64", always_2d=True)
    if audio.size == 0:
        raise ValueError(f"empty speech file: {path}")
    if not np.isfinite(audio).all():
        raise ValueError(f"nonfinite audio samples: {path}")
    mono = np.mean(audio, axis=1)
    if native_rate != sample_rate_hz:
        from math import gcd

        divisor = gcd(int(native_rate), sample_rate_hz)
        mono = resample_poly(mono, sample_rate_hz // divisor, int(native_rate) // divisor)
    mono = mono - float(np.mean(mono))
    peak = float(np.max(np.abs(mono)))
    if peak < 1e-08:
        raise ValueError(f"silent speech file: {path}")
    return (mono / peak).astype(np.float64)


def tile_to_length(source: np.ndarray, target_samples: int) -> np.ndarray:
    if len(source) >= target_samples:
        return source[:target_samples].copy()
    repeats = int(np.ceil(target_samples / len(source)))
    return np.tile(source, repeats)[:target_samples]


def add_noise(
    clean: np.ndarray,
    kind: str,
    snr_db: float | None,
    seed: int,
    sample_rate_hz: int,
    active_mask: np.ndarray | None = None,
) -> np.ndarray:
    """Independent per-channel additive perturbations at specified global SNR.

    This is a stress-test model, not a spatially localized robot or interferer.
    """
    if kind == "none":
        return clean.copy()
    if snr_db is None:
        raise ValueError("snr_db is required unless noise_type is 'none'")
    rng = np.random.default_rng(seed)
    (channels, samples) = clean.shape
    if kind == "white":
        raw = rng.normal(size=clean.shape)
    elif kind == "pink":
        frequency = np.fft.rfftfreq(samples, d=1 / sample_rate_hz)
        spectrum = rng.normal(size=(channels, len(frequency))) + 1j * rng.normal(
            size=(channels, len(frequency))
        )
        spectrum /= np.sqrt(np.maximum(frequency, 1))[None, :]
        spectrum[:, 0] = 0
        raw = np.fft.irfft(spectrum, n=samples, axis=1)
    elif kind == "tonal":
        t = np.arange(samples) / sample_rate_hz
        f0 = rng.uniform(80, 180)
        phase = rng.uniform(0, 2 * np.pi, size=channels)
        raw = sum(
            (np.sin(2 * np.pi * k * f0 * t[None, :] + phase[:, None] * k) / k for k in (1, 2, 3, 4))
        )
    elif kind == "impulsive":
        raw = np.zeros_like(clean)
        count = max(1, int(np.ceil(samples / sample_rate_hz * 8)))
        width = max(1, int(round(0.003 * sample_rate_hz)))
        for channel in range(channels):
            starts = rng.integers(0, max(1, samples - width), size=count)
            for start in starts:
                end = min(samples, start + width)
                raw[channel, start:end] += rng.normal() * np.hanning(2 * (end - start))[0::2]
    else:
        raise ValueError(f"unknown noise_type: {kind}")
    if active_mask is None:
        active_mask = np.ones(samples, dtype=bool)
    if active_mask.shape != (samples,) or not np.any(active_mask):
        raise ValueError("active_mask must select at least one sample")
    signal_power = float(np.mean(clean[:, active_mask] ** 2))
    raw_power = float(np.mean(raw[:, active_mask] ** 2))
    if signal_power <= 1e-16 or raw_power <= 1e-16:
        raise ValueError("zero-energy signal or noise")
    gain = np.sqrt(signal_power / raw_power / 10 ** (snr_db / 10))
    return clean + gain * raw
