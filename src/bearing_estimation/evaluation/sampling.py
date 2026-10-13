"""Evenly spaced frame selection over the entire trajectory."""

from __future__ import annotations
import numpy as np


def select_frame_indices(total: int, maximum: int | None) -> np.ndarray:
    """Keep all frames, or cover the full scene at evenly spaced times."""
    if total <= 0:
        raise ValueError("a scene must contain an analysis frame")
    if maximum is None or maximum >= total:
        return np.arange(total, dtype=int)
    if maximum <= 0:
        raise ValueError("--max-frames-per-scene must be positive")
    if maximum == 1:
        return np.asarray([total // 2], dtype=int)
    return np.rint(np.linspace(0, total - 1, maximum)).astype(int)
