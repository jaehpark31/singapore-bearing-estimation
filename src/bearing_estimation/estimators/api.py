"""A common frame/result contract over the numerical kernels."""

from __future__ import annotations

from dataclasses import dataclass
import numpy as np
from .mel import MelWeightedSRP
from .pra import PraSRP
from .srp import SRPPhat


@dataclass(frozen=True)
class BearingEstimate:
    method: str
    azimuth_deg: float
    grid_deg: np.ndarray
    raw_scores: np.ndarray
    peak_margin: float | None
    frequency_weights: np.ndarray | None
    geometry_evidence: str


class FrameEstimator:
    """Real [microphone, sample] frame in; local horizontal bearing/map out.

    Defaults to pyroomacoustics SRP-PHAT (pra). The historical baseline method
    explicitly selects the custom delay-domain implementation.
    Peak margin is uncalibrated and available only for the custom baseline.
    The lower-level classes remain available for controlled benchmark stages.
    """

    def __init__(
        self,
        geometry,
        method="pra",
        sample_rate_hz=48000,
        frame_samples=1920,
        grid_deg=2,
        band_hz=(300, 4000),
    ):
        if method not in {"baseline", "pra", "mel_hard", "mel_soft"}:
            raise ValueError(f"Unknown estimator method: {method}")
        self.method, self.geometry = method, geometry
        self.baseline = SRPPhat(geometry, sample_rate_hz, frame_samples, grid_deg, band_hz)
        self.model = None
        if method == "pra":
            self.model = PraSRP(geometry, sample_rate_hz, frame_samples, grid_deg, band_hz)
        elif method in {"mel_hard", "mel_soft"}:
            self.model = MelWeightedSRP(self.baseline)

    def predict(self, frame) -> BearingEstimate:
        frame = np.asarray(frame, dtype=float)
        if frame.shape != (self.geometry.channels, self.baseline.frame_samples):
            raise ValueError("Frame shape must match microphone count and configured frame samples")
        if not np.isfinite(frame).all():
            raise ValueError("Frame contains nonfinite samples")
        if self.method == "baseline":
            angle, margin, scores = self.baseline.estimate_with_scores(frame)
            weights = None
        elif self.method == "pra":
            angle, scores = self.model.estimate(frame)
            margin, weights = None, None
        else:
            angle, scores, weights = self.model.estimate(frame, self.method)
            margin = None
        return BearingEstimate(
            self.method,
            angle,
            self.baseline.grid.copy(),
            scores,
            margin,
            weights,
            self.geometry.evidence,
        )
