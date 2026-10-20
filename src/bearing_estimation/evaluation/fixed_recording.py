"""Unsmoothened PRA frames aligned to a canonical source, with fixed measured-pose truth."""

from time import perf_counter
import numpy as np
from bearing_estimation.audio.alignment import bandpass, rms_envelope, match_envelopes
from bearing_estimation.estimators.api import FrameEstimator


def fixed_bearing_frames(
    audio,
    rate,
    reference,
    reference_interval_s,
    geometry,
    truth_deg,
    background=None,
    window_ms=40,
    hop_ms=20,
    grid_deg=2,
    band_hz=(300, 4000),
    reference_activity_db=20,
    failure_threshold_deg=15,
):
    """Estimate raw frames; source activity is an offline annotation, never estimator input.

    Background is measured separately; it controls neither prediction nor scoring.
    A noiseless simulation can omit it. No synthetic noise floor is manufactured.
    """
    audio, reference = np.asarray(audio, dtype=float), np.asarray(reference, dtype=float)
    if (
        audio.ndim != 2
        or audio.shape[1] != geometry.channels
        or not np.isfinite(audio).all()
        or reference.ndim != 1
        or not np.isfinite(reference).all()
    ):
        raise ValueError("finite multichannel audio and a mono reference are required")
    settings = [
        rate,
        truth_deg,
        window_ms,
        hop_ms,
        grid_deg,
        reference_activity_db,
        failure_threshold_deg,
    ]
    if (
        not np.isfinite(settings).all()
        or min(rate, window_ms, hop_ms, grid_deg, reference_activity_db) <= 0
        or not 0 < failure_threshold_deg <= 180
    ):
        raise ValueError("invalid fixed bearing settings or truth")
    a, b = reference_interval_s
    if not np.isfinite([a, b]).all() or not 0 <= a < b <= len(reference) / rate:
        raise ValueError("reference interval must lie within the canonical waveform")
    size, hop = round(window_ms * rate / 1000), round(hop_ms * rate / 1000)
    first_ref, last_ref = round(a * rate), round(b * rate)
    if size < 8 or hop < 1 or last_ref - first_ref < size:
        raise ValueError("reference interval must contain a complete analysis frame")
    filtered = bandpass(audio, rate, band_hz)
    ref_filtered = bandpass(reference, rate, band_hz)[first_ref:last_ref]
    envelope = rms_envelope(filtered, rate)
    ref_envelope = rms_envelope(ref_filtered, rate)
    offset, matches = match_envelopes(envelope, ref_envelope)
    first = round(offset * 0.01 * rate)
    last = first + last_ref - first_ref
    if last > len(audio):
        raise ValueError("complete aligned source interval extends past the recording")
    starts = np.arange(first, last - size + 1, hop)
    ref_starts = np.arange(0, last_ref - first_ref - size + 1, hop)
    ref_power = np.array([np.mean(ref_filtered[s : s + size] ** 2) for s in ref_starts])
    if not np.any(ref_power > 0):
        raise ValueError("reference has zero power in the analysis band")
    active = ref_power >= ref_power.max() * 10 ** (-reference_activity_db / 10)
    bg_power = None
    if background is not None:
        background = np.asarray(background, dtype=float)
        if (
            background.ndim != 2
            or background.shape[1] != geometry.channels
            or not np.isfinite(background).all()
        ):
            raise ValueError("background must have the same original microphone channels")
        bg_power = float(np.mean(bandpass(background, rate, band_hz) ** 2))
        if bg_power <= 0:
            raise ValueError("external background has zero band power")
    model = FrameEstimator(geometry, "pra", rate, size, grid_deg, band_hz)
    rows, maps = [], []
    truth = float(truth_deg % 360)
    for index, start in enumerate(starts):
        t0 = perf_counter()
        result = model.predict(audio[start : start + size].T)
        elapsed_ms = (perf_counter() - t0) * 1000
        error = float(abs((result.azimuth_deg - truth + 180) % 360 - 180))
        power = float(np.mean(filtered[start : start + size] ** 2))
        rows.append(
            dict(
                frame_index=index,
                frame_start_s=float(start / rate),
                frame_center_s=float((start + size / 2) / rate),
                source_center_s=float((first_ref + index * hop + size / 2) / rate),
                method="pra",
                estimated_deg=result.azimuth_deg,
                truth_deg=truth,
                reference_active=bool(active[index]),
                error_deg=error if active[index] else None,
                band_power_contrast_db=float(10 * np.log10(max(power, 1e-24) / bg_power))
                if bg_power is not None
                else None,
                estimate_ms=elapsed_ms,
            )
        )
        maps.append(result.raw_scores)
    angles = np.array([row["estimated_deg"] for row in rows])
    errors = np.abs((angles[active] - truth + 180) % 360 - 180)
    pairs = active[1:] & active[:-1]
    changes = np.abs((np.diff(angles) + 180) % 360 - 180)[pairs]
    alignment_valid = bool(matches[offset] >= 0.65)
    summary = dict(
        frames=len(rows),
        reference_active_frames=int(active.sum()),
        alignment_pearson=float(matches[offset]),
        alignment_passes_review_heuristic=alignment_valid,
        active_mae_deg=float(np.mean(errors)) if alignment_valid else None,
        active_median_error_deg=float(np.median(errors)) if alignment_valid else None,
        active_p95_error_deg=float(np.percentile(errors, 95)) if alignment_valid else None,
        active_failure_fraction=float(np.mean(errors > failure_threshold_deg))
        if alignment_valid
        else None,
        failure_threshold_deg=failure_threshold_deg,
        active_circular_variance=float(1 - abs(np.mean(np.exp(1j * np.deg2rad(angles[active])))))
        if alignment_valid
        else None,
        active_adjacent_change_median_deg=float(np.median(changes))
        if len(changes) and alignment_valid
        else None,
        note="One fixed take, overlapping frames are not independent repetitions. Truth is supplied measured pose, not fitted to estimates. Reference-active annotation is offline source knowledge, not deployed VAD or estimator input. No temporal smoothing.",
    )
    analysis = dict(
        method="pra",
        sample_rate_hz=rate,
        frame_samples=size,
        hop_samples=hop,
        grid_deg=grid_deg,
        band_hz=list(band_hz),
        speed_of_sound_m_s=343,
        interval_s=[first / rate, last / rate],
        reference_interval_s=[first_ref / rate, last_ref / rate],
        reference_activity_db_below_peak=reference_activity_db,
        display_mask="reference_activity",
        energy_gate_db=None,
        background_band_power=bg_power,
        frame_time="window centre",
        window="Hann",
        source_count=1,
        mode="far",
        temporal_average_maps=1,
        output_dimension="horizontal azimuth only",
        alignment_note="10 ms RMS-envelope Pearson candidate, not sample-accurate synchronization. Review plot; threshold 0.65 is a heuristic, not confidence.",
    )
    evidence = dict(
        envelope_time_s=(np.arange(len(envelope)) + 0.5) * 0.01,
        recorded_band_envelope=envelope,
        reference_band_envelope=ref_envelope,
        alignment_scores=matches,
        correlation_start_s=np.arange(len(matches)) * 0.01,
    )
    return rows, np.array(maps), model.baseline.grid.copy(), summary, analysis, evidence
