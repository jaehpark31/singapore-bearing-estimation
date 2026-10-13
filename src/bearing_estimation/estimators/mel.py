"""Observed-audio Mel guidance for delay-domain GCC-PHAT/SRP-PHAT.

The Mel filterbank is used only to estimate frequency reliability. It never
replaces the complex microphone spectra. Weights are applied *after* PHAT
normalization, when they cannot be cancelled by the normalization itself.
"""

from __future__ import annotations
import numpy as np
from bearing_estimation.estimators.srp import SRPPhat

METHODS = ("baseline", "mel_hard", "mel_soft")


def hz_to_mel(hz):
    return 2595.0 * np.log10(1.0 + np.asarray(hz) / 700.0)


def mel_to_hz(mel):
    return 700.0 * (10.0 ** (np.asarray(mel) / 2595.0) - 1.0)


class MelWeightedSRP:
    def __init__(self, baseline: SRPPhat, n_mels: int = 24, hard_fraction: float = 0.5):
        if n_mels < 4 or not 0 < hard_fraction < 1:
            raise ValueError("invalid Mel selection parameters")
        self.baseline = baseline
        self.n_mels = n_mels
        self.hard_fraction = hard_fraction
        self.bin_ids = np.flatnonzero(baseline.band)
        frequency = np.fft.rfftfreq(baseline.frame_samples, 1 / baseline.sample_rate_hz)[
            self.bin_ids
        ]
        edges = mel_to_hz(
            np.linspace(hz_to_mel(frequency[0]), hz_to_mel(frequency[-1]), n_mels + 2)
        )
        h = np.empty((n_mels, len(frequency)), dtype=float)
        for b in range(n_mels):
            left = (frequency - edges[b]) / (edges[b + 1] - edges[b])
            right = (edges[b + 2] - frequency) / (edges[b + 2] - edges[b + 1])
            h[b] = np.maximum(0, np.minimum(left, right))
        assert np.all(h.sum(axis=1) > 0)
        self.h_norm = h / h.sum(axis=1, keepdims=True)
        self.h = h
        self.coverage = h.sum(axis=0)
        self.frequency_hz = frequency

    def frequency_weights(self, spectrum: np.ndarray, method: str) -> np.ndarray:
        """Return weights on original linear FFT bins from observed channels only."""
        if method not in METHODS:
            raise ValueError(method)
        weights = np.zeros(spectrum.shape[1], dtype=float)
        if method == "baseline":
            weights[self.bin_ids] = 1
            return weights
        power = np.mean(np.abs(spectrum[:, self.bin_ids]) ** 2, axis=0)
        band_energy = self.h_norm @ power
        if method == "mel_hard":
            keep = np.zeros(self.n_mels, dtype=float)
            order = np.argsort(-band_energy, kind="stable")
            keep[order[: round(self.n_mels * self.hard_fraction)]] = 1
            score = np.divide(
                self.h.T @ keep,
                self.coverage,
                out=np.zeros_like(power),
                where=self.coverage > 1e-12,
            )
            weights[self.bin_ids] = (score >= 0.5).astype(float)
        else:
            scale = np.median(band_energy) + 1e-12
            band_weight = np.clip(np.sqrt((band_energy + 1e-12) / scale), 0.35, 2.0)
            mapped = np.divide(
                self.h.T @ band_weight,
                self.coverage,
                out=np.ones_like(power),
                where=self.coverage > 1e-12,
            )
            mapped /= max(float(mapped.mean()), 1e-12)
            weights[self.bin_ids] = mapped
        return weights

    def scores(self, frame: np.ndarray, method: str) -> tuple[np.ndarray, np.ndarray]:
        b = self.baseline
        if frame.shape != (b.geometry.channels, b.frame_samples):
            raise ValueError("frame shape mismatch")
        spectrum = np.fft.rfft(frame * b.window[None, :], axis=1)
        cross = spectrum[b.i] * np.conj(spectrum[b.j])
        cross /= np.maximum(np.abs(cross), 1e-12)
        weights = self.frequency_weights(spectrum, method)
        cross *= weights[None, :]
        corr = np.fft.irfft(cross, n=b.frame_samples, axis=1)
        pair = np.arange(len(b.i))[:, None]
        a = corr[pair, b.floor % b.frame_samples]
        c = corr[pair, (b.floor + 1) % b.frame_samples]
        return ((a + b.fraction * (c - a)).sum(axis=0), weights)

    def estimate(self, frame: np.ndarray, method: str) -> tuple[float, np.ndarray, np.ndarray]:
        (scores, weights) = self.scores(frame, method)
        return (float(self.baseline.grid[int(np.argmax(scores))]), scores, weights)
