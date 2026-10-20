"""Frame-wise horizontal bearing on recorded channels, without nominal direction input."""

from time import perf_counter
import numpy as np
from bearing_estimation.audio.alignment import bandpass
from bearing_estimation.estimators.api import FrameEstimator


def _span(interval, audio, rate, name):
    a, b = interval
    if not np.isfinite([a, b]).all() or not 0 <= a < b <= len(audio) / rate:
        raise ValueError(f"{name} must be an ordered interval inside the WAV")
    return round(a * rate), round(b * rate)


def estimate_recorded_frames(
    audio,
    sample_rate_hz,
    geometry,
    interval_s,
    background_interval_s,
    method="pra",
    window_ms=40,
    hop_ms=20,
    grid_deg=2,
    band_hz=(300, 4000),
    energy_gate_db=6,
):
    """Estimate every frame; an explicit background power gate controls display only.

    User-reported directions are deliberately absent from this function.
    The energy gate is a diagnostic heuristic, not operational VAD or truth.
    """
    audio = np.asarray(audio, dtype=float)
    if audio.ndim != 2 or audio.shape[1] != geometry.channels or not np.isfinite(audio).all():
        raise ValueError("audio must be finite [samples, geometry channels]")
    settings = [sample_rate_hz, window_ms, hop_ms, energy_gate_db]
    if not np.isfinite(settings).all() or min(sample_rate_hz, window_ms, hop_ms) <= 0:
        raise ValueError("sample rate, window and hop must be positive and settings finite")
    first, last = _span(interval_s, audio, sample_rate_hz, "analysis interval")
    bg_first, bg_last = _span(background_interval_s, audio, sample_rate_hz, "background interval")
    if bg_first < last and bg_last > first:
        raise ValueError("background and analysis intervals must not overlap")
    size = round(sample_rate_hz * window_ms / 1000)
    hop = round(sample_rate_hz * hop_ms / 1000)
    if size < 8 or hop < 1 or last - first < size:
        raise ValueError("analysis interval must contain a frame; invalid frame or hop size")
    model = FrameEstimator(geometry, method, sample_rate_hz, size, grid_deg, band_hz)
    filtered = bandpass(audio, sample_rate_hz, band_hz)
    background_power = float(np.mean(filtered[bg_first:bg_last] ** 2))
    if background_power <= 0:
        raise ValueError(
            "background interval has zero band power; choose a recorded noise interval"
        )
    rows, maps = [], []
    for start in range(first, last - size + 1, hop):
        frame_power = float(np.mean(filtered[start : start + size] ** 2))
        contrast = float(10 * np.log10(max(frame_power, 1e-24) / background_power))
        t0 = perf_counter()
        result = model.predict(audio[start : start + size].T)
        elapsed_ms = (perf_counter() - t0) * 1000
        rows.append(
            dict(
                frame_index=len(rows),
                frame_start_s=start / sample_rate_hz,
                frame_center_s=(start + size / 2) / sample_rate_hz,
                method=result.method,
                estimated_deg=result.azimuth_deg,
                energy_gate=bool(contrast >= energy_gate_db),
                band_power_contrast_db=contrast,
                estimate_ms=elapsed_ms,
            )
        )
        maps.append(result.raw_scores)
    summary = dict(
        frames=len(rows),
        energy_gated_frames=sum(row["energy_gate"] for row in rows),
        note="Qualitative function check only; not calibration or accuracy evaluation. No measured bearing truth or angular-error statistics. Energy gate is not VAD or calibrated source detection.",
    )
    analysis = dict(
        method=method,
        sample_rate_hz=sample_rate_hz,
        frame_samples=size,
        hop_samples=hop,
        grid_deg=grid_deg,
        band_hz=list(band_hz),
        speed_of_sound_m_s=343,
        interval_s=[first / sample_rate_hz, last / sample_rate_hz],
        background_interval_s=list(background_interval_s),
        energy_gate_db=energy_gate_db,
        background_band_power=background_power,
        frame_time="window centre",
        window="Hann",
        source_count=1,
        mode="far",
        output_dimension="horizontal azimuth only",
    )
    return rows, np.array(maps), model.baseline.grid.copy(), summary, analysis
