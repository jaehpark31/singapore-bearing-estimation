"""Frequency-domain pyroomacoustics SRP, with the configured paired settings."""

from __future__ import annotations
import numpy as np
import pyroomacoustics as pra
from bearing_estimation.geometry.arrays import Geometry


class PraSRP:
    """Horizontal far-field PRA search; distinct from delay-domain custom SRP."""

    def __init__(
        self,
        geometry: Geometry,
        sample_rate_hz=48000,
        frame_samples=1920,
        grid_deg=2,
        band_hz=(300, 4000),
    ):
        self.geometry = geometry
        self.sample_rate_hz = sample_rate_hz
        self.frame_samples = frame_samples
        self.grid = np.arange(0, 360, grid_deg)
        self.window = np.hanning(frame_samples)
        frequency = np.fft.rfftfreq(frame_samples, 1 / sample_rate_hz)
        self.bins = np.flatnonzero((frequency >= band_hz[0]) & (frequency <= band_hz[1]))
        self.model = pra.doa.SRP(
            geometry.xyz_m.T[:2],
            fs=sample_rate_hz,
            nfft=frame_samples,
            c=343,
            num_src=1,
            mode="far",
            azimuth=np.deg2rad(self.grid),
        )

    def estimate(self, frame):
        if frame.shape != (self.geometry.channels, self.frame_samples):
            raise ValueError("PRA input must have shape [microphones, frame_samples]")
        spectrum = np.fft.rfft(frame * self.window[None, :], axis=1)[:, :, None]
        self.model.locate_sources(spectrum, freq_bins=self.bins)
        scores = np.asarray(self.model.grid.values, dtype=float).copy()
        return (float(self.grid[int(np.argmax(scores))]), scores)
