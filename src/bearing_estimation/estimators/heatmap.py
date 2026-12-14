"""Clip spectra, the network's phase features and the SRP-PHAT baseline.

Frames are Hann-windowed rfft spectra (40 ms, 20 ms hop at 48 kHz) of the 300–4000 Hz bins.
The SRP-PHAT baseline whitens each bin (PHAT) and steers it to a horizontal far-field azimuth
grid; a bin's value is the mean pairwise steered coherence (|Σ_m Y_m a_m*|² − M) / (M(M − 1)).
Bins are averaged into log-spaced bands, and the estimate is the argmax of the frame-mean map
over the valid bands, weighted by their bin counts. Azimuth is measured in the array frame from
+x towards +y, like ``truth_local_azimuth_deg``.
"""

from __future__ import annotations
import numpy as np

LEVEL_RANGE_DB = 60.0


class Heatmapper:
    def __init__(
        self,
        xyz_m,
        rate_hz=48000,
        frame_samples=1920,
        hop_samples=960,
        grid_deg=2,
        band_hz=(300.0, 4000.0),
        bands=24,
        c_m_s=343.0,
    ):
        xyz = np.asarray(xyz_m, float)
        (self.rate_hz, self.frame_samples, self.hop_samples) = (rate_hz, frame_samples, hop_samples)
        self.microphones = len(xyz)
        self.window = np.hanning(frame_samples)
        frequency = np.fft.rfftfreq(frame_samples, 1 / rate_hz)
        self.bins = np.flatnonzero((frequency >= band_hz[0]) & (frequency <= band_hz[1]))
        self.frequency_hz = frequency[self.bins]
        self.edges_hz = np.geomspace(*band_hz, bands + 1)
        band = np.clip(
            np.searchsorted(self.edges_hz, frequency[self.bins], "right") - 1, 0, bands - 1
        )
        self.bins_per_band = np.bincount(band, minlength=bands)
        if self.bins_per_band.min() < 1:
            raise ValueError("every band needs at least one frequency bin; use fewer bands")
        self.pool = np.eye(bands)[band] / self.bins_per_band  # (bins, bands)
        self.azimuth_deg = np.arange(0, 360, grid_deg, dtype=float)
        direction = np.stack(
            [np.cos(np.deg2rad(self.azimuth_deg)), np.sin(np.deg2rad(self.azimuth_deg))]
        )
        # A plane wave from direction u reaches microphone p earlier by p·u / c; undo that lead.
        lead_s = xyz[:, :2] @ direction / c_m_s  # (microphones, azimuths)
        f = frequency[self.bins][:, None, None]
        self.steer = np.exp(-2j * np.pi * f * lead_s[None]).astype(np.complex64)

    def spectra(self, audio, starts):
        """Windowed spectra (frames, bins, microphones) of ``audio`` (microphones × samples)."""
        index = np.asarray(starts)[:, None] + np.arange(self.frame_samples)
        frames = np.asarray(audio)[:, index] * self.window  # (microphones, frames, samples)
        spectrum = np.fft.rfft(frames, axis=-1)[..., self.bins]
        return spectrum.transpose(1, 2, 0).astype(np.complex64)

    def all_spectra(self, audio):
        """Spectra of every full frame of ``audio``, from sample 0 on."""
        n = np.asarray(audio).shape[1]
        return self.spectra(audio, np.arange(0, n - self.frame_samples + 1, self.hop_samples))

    def frame_maps(self, spectra):
        """Band maps (frames, bands, azimuths)."""
        whitened = spectra / np.maximum(np.abs(spectra), 1e-20)
        steered = np.matmul(whitened.transpose(1, 0, 2), self.steer)  # (bins, frames, azimuths)
        m = self.microphones
        coherence = (np.abs(steered) ** 2 - m) / (m * (m - 1))
        return np.einsum("fta,fb->tba", coherence, self.pool)

    def srp_deg(self, spectra, fmax_hz=np.inf):
        """SRP-PHAT baseline of a clip's spectra: bands above ``fmax_hz`` are left out."""
        valid = self.edges_hz[1:] <= fmax_hz * (1 + 1e-9)
        mean = self.frame_maps(spectra).mean(axis=0).astype(np.float32)
        return float(self.azimuth_deg[np.argmax((self.bins_per_band * valid) @ mean)])


def phase_features(spectra, valid_bins):
    """Inputs of the direct-path phase network for clip spectra (frames, bins, microphones).

    ``ipd`` (frames, bins, M − 1, 2): real and imaginary part of Y_m Y_0* / |Y_m Y_0| for
    m = 1…M−1. It keeps no magnitude and no reference phase, so the source signal cannot be
    recovered from it. Levels in [0, 1] (0 = 60 dB below the clip's loudest): ``frame_level``
    (frames) over valid bins and microphones, ``bin_level`` (bins) over frames and microphones.
    Bins above fmax (``valid_bins`` False) are zero.
    """
    cross = spectra[..., 1:] * spectra[..., :1].conj()
    size = np.abs(cross)
    ipd = np.divide(cross, size, out=np.zeros_like(cross), where=size > 0)
    ipd[:, ~valid_bins] = 0
    power = np.abs(spectra) ** 2

    def level(p):
        db = 10 * np.log10(np.maximum(p, 1e-30))
        return np.clip(1 + (db - db.max()) / LEVEL_RANGE_DB, 0, 1)

    return dict(
        ipd=np.stack([ipd.real, ipd.imag], axis=-1).astype(np.float16),
        frame_level=level(power[:, valid_bins].mean(axis=(1, 2))).astype(np.float16),
        bin_level=level(power.mean(axis=(0, 2)) * valid_bins).astype(np.float16),
    )
