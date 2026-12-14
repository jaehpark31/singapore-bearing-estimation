"""Effective surface absorption that makes a shoebox's specular decay match target decay times.

Empty, smooth shoebox models decay far more slowly than furnished rooms: horizontal reflections
between hard walls rarely meet an absorbing ceiling, while furniture would scatter them there.
This module adds one absorption offset Δα per octave band to chosen surfaces (an *effective*
absorption standing in for furniture and scattering) until the median T10 of an image-source
model with locally reacting surfaces matches a target. That model matches PFFDTD within 5 %
at 1–2 kHz and underestimates its decay at 250–500 Hz.
"""

from __future__ import annotations
import numpy as np
from scipy.signal import butter, sosfiltfilt
from bearing_estimation.io.pffdtd import OCTAVES_11_HZ


def paris_absorption(admittance):
    """Random-incidence absorption of a locally reacting surface of real normalized admittance."""
    theta = np.linspace(0, np.pi / 2, 4001)
    r = (np.cos(theta) - admittance) / (np.cos(theta) + admittance)
    return float(np.trapezoid((1 - r**2) * np.sin(2 * theta), theta))


SHOEBOX_SURFACES = (("wall_x0", "wall_x1"), ("wall_y0", "wall_y1"), ("floor", "ceiling"))


def shoebox_ism(room_m, source, receivers, admittance, fs_hz, n, c):
    """Specular image-source RIRs (direct 1/(4πd)) of a shoebox with real, frequency-independent
    normalized admittances: one value for all surfaces, or a dict keyed by ``floor``, ``ceiling``
    and ``wall_x0/x1/y0/y1``. Each reflection uses the locally reacting plane-wave coefficient
    R(θ) = (cos θ − Y)/(cos θ + Y); delays are rounded to samples."""
    (room, source) = (np.asarray(room_m, float), np.asarray(source, float))
    if not isinstance(admittance, dict):
        admittance = {s: admittance for pair in SHOEBOX_SURFACES for s in pair}
    reach = c * n / fs_hz
    (coords, low_counts, high_counts) = ([], [], [])
    for axis in range(3):
        i = np.arange(-int(reach / (2 * room[axis])) - 1, int(reach / (2 * room[axis])) + 2)
        coords.append(np.r_[2 * i * room[axis] + source[axis], 2 * i * room[axis] - source[axis]])
        # Image 2iL + x: |i| reflections on each wall; 2iL − x: |i − 1| on the low, |i| on the high.
        low_counts.append(np.r_[np.abs(i), np.abs(i - 1)])
        high_counts.append(np.r_[np.abs(i), np.abs(i)])

    def grid(values):
        return np.stack(np.meshgrid(*values, indexing="ij"), axis=-1).reshape(-1, 3)

    (images, low, high) = (grid(coords), grid(low_counts), grid(high_counts))
    y_low = np.array([admittance[pair[0]] for pair in SHOEBOX_SURFACES])
    y_high = np.array([admittance[pair[1]] for pair in SHOEBOX_SURFACES])
    rirs = np.zeros((len(receivers), n))
    for rir, receiver in zip(rirs, np.asarray(receivers, float)):
        offset = images - receiver
        d = np.linalg.norm(offset, axis=1)
        keep = d < reach
        (offset, d) = (offset[keep], d[keep])
        cos = np.abs(offset) / d[:, None]
        amplitude = np.prod(_reflection(cos, y_low) ** low[keep], axis=1) * np.prod(
            _reflection(cos, y_high) ** high[keep], axis=1
        )
        k = np.round(d / c * fs_hz).astype(int)
        inside = k < n
        np.add.at(rir, k[inside], amplitude[inside] / (4 * np.pi * d[inside]))
    return rirs


def _reflection(cos, admittance):
    return np.divide(
        cos - admittance, cos + admittance, out=np.ones_like(cos), where=cos + admittance > 0
    )


def decay_time_s(x, fs_hz, center_hz, top_db=-5.0, bottom_db=-25.0):
    """Octave-band reverberation time from a straight-line fit to the Schroeder decay of the
    channel-averaged band energy between ``top_db`` and ``bottom_db`` (T20 by default),
    extrapolated to 60 dB; NaN when the decay does not reach 3 dB below ``bottom_db``."""
    sos = butter(
        3, (center_hz / np.sqrt(2), center_hz * np.sqrt(2)), btype="band", fs=fs_hz, output="sos"
    )
    energy = np.atleast_2d(sosfiltfilt(sos, x, axis=-1) ** 2).mean(axis=0)
    edc = np.cumsum(energy[::-1])[::-1]
    edc_db = 10 * np.log10(np.maximum(edc, 1e-300) / edc[0])
    if edc_db.min() > bottom_db - 3:
        return float("nan")
    t = np.arange(len(edc_db)) / fs_hz
    fit = (edc_db <= top_db) & (edc_db >= bottom_db)
    return float(-60 / np.polyfit(t[fit], edc_db[fit], 1)[0])

MAX_ABSORPTION = 0.95  # PFFDTD's locally reacting fit tops out at 0.9512
(_FS_HZ, _DURATION_S, _C) = (16000, 0.5, 343.0)
_Y = np.geomspace(1e-4, 1.0, 4000)
_ALPHA = np.array([paris_absorption(y) for y in _Y])
(_Y, _ALPHA) = (_Y[: np.argmax(_ALPHA) + 1], _ALPHA[: np.argmax(_ALPHA) + 1])  # increasing branch


def admittance(alpha):
    """Real normalized admittance whose random-incidence (Paris) absorption is ``alpha``."""
    return float(np.interp(np.clip(alpha, _ALPHA[0], MAX_ABSORPTION), _ALPHA, _Y))


def image_source_t10_s(room_m, surface_alpha, pairs, band_hz):
    """Median T10 over (source, receivers) pairs of the image-source model in one octave band,
    with frequency-independent admittances from ``surface_alpha`` (surface → absorption)."""
    y = {surface: admittance(a) for surface, a in surface_alpha.items()}
    n = int(_DURATION_S * _FS_HZ)
    times = [
        decay_time_s(rir, _FS_HZ, band_hz, bottom_db=-15.0)
        for source, receivers in pairs
        for rir in shoebox_ism(room_m, source, receivers, y, _FS_HZ, n, _C)
    ]
    return float(np.nanmedian(times))


def calibrate(room_m, surface_materials, absorption, pairs, targets_s, adjust, corrections=None):
    """Per-band absorption offsets for the surfaces in ``adjust``.

    ``absorption`` maps material names to 11 octave coefficients (16 Hz–16 kHz),
    ``surface_materials`` the six surfaces to names, ``targets_s`` octave centre (Hz) to target
    T10. ``corrections`` (band → PFFDTD T10 / image-source T10 at a previous offset) divide the
    targets, so the image-source fit aims at what PFFDTD will produce. Returns {band:
    dict(delta_alpha, image_source_t10_s, image_source_target_t10_s, reached)}; offsets are
    bisected within the range that keeps every adjusted coefficient in [0.01, 0.95].
    """
    result = {}
    for band, wanted in sorted(targets_s.items()):
        target = wanted / (corrections or {}).get(band, 1.0)
        k = OCTAVES_11_HZ.index(band)
        base = {s: absorption[m][k] for s, m in surface_materials.items()}

        def t10(delta):
            alpha = {
                s: float(np.clip(a + delta, 0.01, MAX_ABSORPTION)) if s in adjust else a
                for s, a in base.items()
            }
            return image_source_t10_s(room_m, alpha, pairs, band)

        (low, high) = (
            0.01 - min(base[s] for s in adjust),
            MAX_ABSORPTION - max(base[s] for s in adjust),
        )
        if t10(high) > target:
            low = high
        elif t10(low) < target:
            high = low
        for _ in range(18):
            middle = 0.5 * (low + high)
            (low, high) = (middle, high) if t10(middle) > target else (low, middle)
        delta = 0.5 * (low + high)
        achieved = t10(delta)
        result[band] = dict(
            delta_alpha=delta,
            image_source_t10_s=achieved,
            image_source_target_t10_s=target,
            reached=bool(abs(achieved / target - 1) < 0.02),
        )
    return result


def offset_absorption(coefficients, offsets):
    """Apply per-band offsets ({band: Δα}) to 11 octave coefficients: interpolated in log
    frequency between calibrated bands, held beyond them, clipped to [0.01, 0.95]."""
    bands = sorted(offsets)
    delta = np.interp(np.log(OCTAVES_11_HZ), np.log(bands), [offsets[b] for b in bands])
    return [float(np.clip(a + d, 0.01, MAX_ABSORPTION)) for a, d in zip(coefficients, delta)]
