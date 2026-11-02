"""Shared source alignment and unsmoothed bearings; no placement enters the estimator."""

from time import perf_counter
import numpy as np
from bearing_estimation.audio.alignment import bandpass, rms_envelope, match_envelopes
from bearing_estimation.estimators.api import FrameEstimator


def align_source(audio, reference, rate, reference_interval_s):
    a, b = reference_interval_s
    if not 0 <= a < b <= len(reference) / rate:
        raise ValueError("reference interval outside canonical source")
    first_ref, last_ref = round(a * rate), round(b * rate)
    filtered = bandpass(audio, rate, (300, 4000))
    ref_filtered = bandpass(reference, rate, (300, 4000))[first_ref:last_ref]
    envelope, ref_envelope = rms_envelope(filtered, rate), rms_envelope(ref_filtered, rate)
    offset, scores = match_envelopes(envelope, ref_envelope)
    first = round(offset * 0.01 * rate)
    last = first + last_ref - first_ref
    if last > len(audio):
        raise ValueError("complete source window does not fit recording")
    return dict(
        first=first,
        last=last,
        first_ref=first_ref,
        last_ref=last_ref,
        pearson=float(scores[offset]),
        passes_heuristic=bool(scores[offset] >= 0.65),
    ), dict(
        envelope_time_s=(np.arange(len(envelope)) + 0.5) * 0.01,
        recorded_band_envelope=envelope,
        reference_band_envelope=ref_envelope,
        correlation_start_s=np.arange(len(scores)) * 0.01,
        alignment_scores=scores,
    )


def estimate_dataset_band(
    audio,
    reference,
    rate,
    geometry,
    alignment,
    band_hz,
    window_ms=40,
    hop_ms=20,
    grid_deg=2,
    frame_indices=None,
):
    """All bands share the broadband alignment AND source-activity mask.

    No truth, distance, nominal angle or background is accepted here. This avoids
    fitting directions and prevents a narrow band selecting its own easier frames.
    """
    audio, reference = np.asarray(audio), np.asarray(reference)
    if (
        audio.ndim != 2
        or audio.shape[1] != geometry.channels
        or reference.ndim != 1
        or not np.isfinite(audio).all()
        or not np.isfinite(reference).all()
    ):
        raise ValueError("finite original multichannel audio and mono source required")
    size, hop = round(window_ms * rate / 1000), round(hop_ms * rate / 1000)
    if size < 8 or hop < 1:
        raise ValueError("invalid frame/hop")
    first, last = alignment["first"], alignment["last"]
    a, b = alignment["first_ref"], alignment["last_ref"]
    if not 0 <= first < last <= len(audio) or not 0 <= a < b <= len(reference):
        raise ValueError("aligned intervals outside audio")
    starts = np.arange(first, last - size + 1, hop)
    ref_starts = np.arange(a, b - size + 1, hop)
    if len(starts) != len(ref_starts) or not len(starts):
        raise ValueError("aligned source and capture frame counts must match")
    ref_common = bandpass(reference, rate, (300, 4000))
    ref_band = bandpass(reference, rate, band_hz)
    filtered = bandpass(audio, rate, band_hz)
    powers = np.array([np.mean(ref_common[s : s + size] ** 2) for s in ref_starts])
    if powers.max() <= 0:
        raise ValueError("canonical source has zero broadband power")
    active = powers >= powers.max() * 0.01
    indices = np.arange(len(starts)) if frame_indices is None else np.asarray(frame_indices)
    if (
        indices.ndim != 1
        or not len(indices)
        or indices.dtype.kind not in "iu"
        or np.any(indices < 0)
        or np.any(indices >= len(starts))
        or np.any(indices[1:] <= indices[:-1])
    ):
        raise ValueError(
            "frame indices must be distinct increasing integers inside the source grid"
        )
    model = FrameEstimator(geometry, "pra", rate, size, grid_deg, band_hz)
    rows, maps = [], []
    for index in indices:
        start = starts[index]
        before = perf_counter()
        result = model.predict(audio[start : start + size].T)
        rows.append(
            dict(
                frame_index=int(index),
                frame_start_s=float(start / rate),
                frame_center_s=float((start + size / 2) / rate),
                source_center_s=float((ref_starts[index] + size / 2) / rate),
                method="pra",
                estimated_deg=result.azimuth_deg,
                reference_active=bool(active[index]),
                band_rms_dbfs=float(
                    10 * np.log10(max(np.mean(filtered[start : start + size] ** 2), 1e-24))
                ),
                source_band_rms_dbfs=float(
                    10
                    * np.log10(
                        max(
                            np.mean(ref_band[ref_starts[index] : ref_starts[index] + size] ** 2),
                            1e-24,
                        )
                    )
                ),
                band_power_contrast_db=None,
                estimate_ms=(perf_counter() - before) * 1000,
            )
        )
        maps.append(result.raw_scores)
    return rows, np.array(maps), model.baseline.grid.copy()


def summarize_bearings(rows, alignment_valid, measured_truth_deg, nominal_deg=0):
    """Accuracy is nullable; nominal deviations remain explicitly separate."""
    active = np.array([row["reference_active"] for row in rows])
    angles = np.array([row["estimated_deg"] for row in rows])
    selected = angles[active]
    pairs = active[:-1] & active[1:]
    changes = np.abs((np.diff(angles) + 180) % 360 - 180)[pairs]
    vector = np.mean(np.exp(1j * np.deg2rad(selected)))
    nominal_error = np.abs((selected - nominal_deg + 180) % 360 - 180)
    errors = (
        np.abs((selected - measured_truth_deg + 180) % 360 - 180)
        if measured_truth_deg is not None
        else None
    )
    valid = bool(alignment_valid and len(selected))
    return dict(
        frames=len(rows),
        active_frames=int(active.sum()),
        alignment_valid=valid,
        measured_truth_deg=measured_truth_deg,
        nominal_direction_deg=nominal_deg,
        active_circular_mean_deg=float(np.rad2deg(np.angle(vector)) % 360) if valid else None,
        active_circular_std_deg=float(
            np.rad2deg(np.sqrt(-2 * np.log(np.clip(abs(vector), 1e-12, 1))))
        )
        if valid
        else None,
        active_circular_variance=float(1 - abs(vector)) if valid else None,
        adjacent_change_median_deg=float(np.median(changes)) if valid and len(changes) else None,
        adjacent_change_p95_deg=float(np.percentile(changes, 95))
        if valid and len(changes)
        else None,
        adjacent_jump_over_15deg_fraction=float(np.mean(changes > 15))
        if valid and len(changes)
        else None,
        nominal_deviation_mae_deg=float(np.mean(nominal_error)) if valid else None,
        nominal_deviation_p95_deg=float(np.percentile(nominal_error, 95)) if valid else None,
        nominal_deviation_over_15deg_fraction=float(np.mean(nominal_error > 15)) if valid else None,
        measured_mae_deg=float(np.mean(errors)) if valid and errors is not None else None,
        measured_p95_deg=float(np.percentile(errors, 95)) if valid and errors is not None else None,
        measured_failure_over_15deg_fraction=float(np.mean(errors > 15))
        if valid and errors is not None
        else None,
    )
