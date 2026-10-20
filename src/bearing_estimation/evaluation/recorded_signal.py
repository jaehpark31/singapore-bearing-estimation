"""Signal diagnostics with raw levels and independently observed relative GCC delays."""

import numpy as np
from scipy.signal import welch
from bearing_estimation.audio.alignment import bandpass, rms_envelope


def signal_spectrum(audio, rate):
    size = min(4096, len(audio))
    frequencies, psd = welch(
        audio,
        fs=rate,
        window="hann",
        nperseg=size,
        noverlap=size // 2,
        detrend="constant",
        scaling="density",
        axis=0,
    )
    return frequencies, psd


def relative_gcc_delays(
    audio, rate, geometry, rows, frame_samples, band_hz=(300, 4000), interpolation=8
):
    """Positive lag means channel arrives later than reference USB channel 1.

    Mean PHAT cross spectra of reference-active frames, maximum absolute GCC
    within microphone-spacing bounds. No source direction is used to choose peaks.
    """
    spectrum_sum = np.zeros((geometry.channels, frame_samples // 2 + 1), dtype=complex)
    count = 0
    for row in rows:
        if not row["reference_active"]:
            continue
        first = round(row["frame_start_s"] * rate)
        spectrum = np.fft.rfft(
            audio[first : first + frame_samples].T * np.hanning(frame_samples), axis=1
        )
        cross = spectrum * np.conj(spectrum[:1])
        spectrum_sum += cross / np.maximum(np.abs(cross), 1e-20)
        count += 1
    if not count:
        raise ValueError("GCC needs at least one reference-active frame")
    frequencies = np.fft.rfftfreq(frame_samples, 1 / rate)
    spectrum_sum[:, (frequencies < band_hz[0]) | (frequencies > band_hz[1])] = 0
    size = frame_samples * interpolation
    gcc = np.fft.fftshift(np.fft.irfft(spectrum_sum / count, n=size, axis=1), axes=1)
    lags = (np.arange(size) - size // 2) / interpolation
    delay = []
    for channel in range(geometry.channels):
        if channel == 0:
            delay.append(0.0)
            continue
        bound = np.linalg.norm(geometry.xyz_m[channel] - geometry.xyz_m[0]) / 343 * rate
        selected = np.abs(lags) <= np.ceil(bound * interpolation) / interpolation
        candidates = lags[selected]
        delay.append(float(candidates[np.argmax(np.abs(gcc[channel, selected]))]))
    return np.array(delay)


def background_diagnostics(background, rate, band_hz=(300, 4000)):
    filtered = bandpass(background, rate, band_hz)
    envelope = rms_envelope(filtered, rate)
    db = 20 * np.log10(np.maximum(envelope, 1e-12))
    return dict(
        band_hz=list(band_hz),
        duration_s=len(background) / rate,
        channel_rms_dbfs=(
            20 * np.log10(np.maximum(np.sqrt(np.mean(background**2, axis=0)), 1e-12))
        ).tolist(),
        channel_band_rms_dbfs=(
            20 * np.log10(np.maximum(np.sqrt(np.mean(filtered**2, axis=0)), 1e-12))
        ).tolist(),
        block_band_rms_dbfs_p05_median_p95=np.percentile(db, [5, 50, 95]).tolist(),
        note="Entire separately recorded background retained; block percentiles describe nonstationarity, not isolated clean-speech SNR or calibrated SPL.",
    ), dict(time_s=(np.arange(len(envelope)) + 0.5) * 0.01, band_rms_dbfs=db)
