"""Far-field horizontal SRP-PHAT baseline for frame-wise azimuth."""

from __future__ import annotations
import numpy as np
from bearing_estimation.geometry.arrays import Geometry


class SRPPhat:
    def __init__(
        self,
        geometry: Geometry,
        sample_rate_hz: int,
        frame_samples: int,
        grid_deg: float = 2.0,
        band_hz: tuple[float, float] = (300, 4000),
    ):
        if not np.isfinite(grid_deg) or grid_deg <= 0 or grid_deg >= 360 or 360 / grid_deg % 1 != 0:
            raise ValueError("grid_deg must divide 360 and provide at least two candidates")
        if sample_rate_hz <= 0 or frame_samples < 8:
            raise ValueError("sample_rate_hz must be positive and frame_samples at least 8")
        self.geometry = geometry
        self.sample_rate_hz = sample_rate_hz
        self.frame_samples = frame_samples
        self.grid = np.arange(0, 360, grid_deg)
        self.window = np.hanning(frame_samples)
        (self.i, self.j) = np.triu_indices(geometry.channels, k=1)
        a = np.deg2rad(self.grid)
        direction = np.stack((np.cos(a), np.sin(a), np.zeros_like(a)), axis=1)
        delays = -(geometry.xyz_m @ direction.T) / 343.0
        lag = (delays[self.i] - delays[self.j]) * sample_rate_hz
        self.floor = np.floor(lag).astype(int)
        self.fraction = lag - self.floor
        f = np.fft.rfftfreq(frame_samples, 1 / sample_rate_hz)
        self.band = (f >= band_hz[0]) & (f <= band_hz[1])
        if not self.band.any():
            raise ValueError("frequency band contains no FFT bins")

    def score_map(self, frame: np.ndarray) -> np.ndarray:
        """Return the raw delay-domain SRP map on self.grid."""
        if frame.shape != (self.geometry.channels, self.frame_samples):
            raise ValueError("frame shape does not match geometry and frame_samples")
        if not np.isfinite(frame).all():
            raise ValueError("frame samples must be finite")
        x = np.fft.rfft(frame * self.window[None, :], axis=1)
        cross = x[self.i] * np.conj(x[self.j])
        cross /= np.maximum(np.abs(cross), 1e-12)
        cross[:, ~self.band] = 0
        correlation = np.fft.irfft(cross, n=self.frame_samples, axis=1)
        pair = np.arange(len(self.i))[:, None]
        first = correlation[pair, self.floor % self.frame_samples]
        second = correlation[pair, (self.floor + 1) % self.frame_samples]
        scores = (first + self.fraction * (second - first)).sum(axis=0)
        return scores

    def estimate_with_scores(self, frame: np.ndarray) -> tuple[float, float, np.ndarray]:
        """Calculate one map and its peak/confidence for saved-result workflows."""
        scores = self.score_map(frame)
        winner = int(np.argmax(scores))
        exclusion = max(1, int(round(10 / (self.grid[1] - self.grid[0]))))
        eligible = np.ones(len(scores), dtype=bool)
        eligible[np.arange(winner - exclusion, winner + exclusion + 1) % len(scores)] = False
        second_best = float(np.max(scores[eligible])) if eligible.any() else float(scores[winner])
        confidence = np.clip((scores[winner] - second_best) / (abs(scores[winner]) + 1e-12), 0, 1)
        return (float(self.grid[winner]), float(confidence), scores)

    def estimate(self, frame: np.ndarray) -> tuple[float, float]:
        estimate, confidence, _ = self.estimate_with_scores(frame)
        return estimate, confidence
