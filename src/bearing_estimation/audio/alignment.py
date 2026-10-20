"""Band-limited RMS envelopes and coarse reference alignment; no audio IO."""

from __future__ import annotations

import numpy as np
from scipy.signal import butter, correlate, sosfiltfilt


def bandpass(audio, sample_rate_hz, band_hz):
    low, high = band_hz
    if not 0 < low < high < sample_rate_hz / 2:
        raise ValueError("band_hz must be positive, ordered and below Nyquist")
    if len(audio) < 64:
        raise ValueError("at least 64 samples are required for band filtering")
    sos = butter(4, band_hz, btype="bandpass", fs=sample_rate_hz, output="sos")
    return sosfiltfilt(sos, audio, axis=0)


def rms_envelope(audio, sample_rate_hz, hop_s=0.01):
    """Non-overlapping block RMS, averaging channel powers rather than waveforms."""
    block = round(sample_rate_hz * hop_s)
    if block < 1 or not np.isclose(block / sample_rate_hz, hop_s):
        raise ValueError("envelope hop must be an integer number of samples")
    audio = np.asarray(audio, dtype=float)
    count = len(audio) // block
    if count < 1:
        raise ValueError("audio is shorter than one envelope block")
    shaped = audio[: count * block].reshape(count, block, -1)
    return np.sqrt(np.mean(shaped**2, axis=(1, 2)))


def match_envelopes(recorded, reference):
    """Sliding Pearson correlation. Return the best block offset and all scores.

    This estimates a coarse alignment candidate, not source activity or a
    sample-accurate propagation delay. Inspect its trace before applying it.
    """
    recorded = np.asarray(recorded, dtype=float)
    reference = np.asarray(reference, dtype=float)
    if recorded.ndim != 1 or reference.ndim != 1 or len(reference) < 3:
        raise ValueError("envelopes must be vectors with at least three reference blocks")
    if not np.isfinite(recorded).all() or not np.isfinite(reference).all():
        raise ValueError("envelopes must be finite")
    if len(recorded) < len(reference):
        raise ValueError("recording must contain the complete reference interval")
    centred = reference - reference.mean()
    ref_energy = np.sum(centred**2)
    if ref_energy <= np.finfo(float).eps * np.sum(reference**2):
        raise ValueError("reference envelope has no usable variation")
    size = len(reference)
    sums = np.r_[0.0, np.cumsum(recorded)]
    squares = np.r_[0.0, np.cumsum(recorded**2)]
    variance = np.maximum(
        squares[size:] - squares[:-size] - (sums[size:] - sums[:-size]) ** 2 / size,
        0,
    )
    denominator = np.sqrt(variance * ref_energy)
    valid = denominator > np.finfo(float).tiny
    if not np.any(valid):
        raise ValueError("recorded envelope has no usable variation")
    scores = np.full(len(variance), -1.0)
    numerator = correlate(recorded, centred, mode="valid", method="fft")
    scores[valid] = np.clip(numerator[valid] / denominator[valid], -1, 1)
    return int(np.argmax(scores)), scores
