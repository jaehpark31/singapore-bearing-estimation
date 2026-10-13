"""Source-energy oracle for evaluation and SNR calibration; not an operational VAD."""

from __future__ import annotations
import numpy as np
from bearing_estimation.geometry.motion import local_truth


def oracle_activity(
    dry: np.ndarray, starts: np.ndarray, frame_samples: int, condition: dict, sample_rate_hz: int
) -> np.ndarray:
    """Speech-source energy flag, shifted by direct time of flight; not VAD."""
    energies = []
    for start in starts:
        t_s = (int(start) + frame_samples / 2) / sample_rate_hz
        (_, _, distance, _, _) = local_truth(condition, t_s)
        delay = round(distance / 343.0 * sample_rate_hz)
        source_start = int(start) - delay
        (lo, hi) = (max(0, source_start), min(len(dry), source_start + frame_samples))
        excerpt = dry[lo:hi] if hi > lo else np.zeros(1)
        energies.append(float(np.mean(excerpt**2)))
    energy = np.asarray(energies)
    return energy >= max(float(energy.max()) * 0.01, 1e-08)
