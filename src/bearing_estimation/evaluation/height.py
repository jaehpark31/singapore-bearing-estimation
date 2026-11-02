"""Source-paired height metrics and controlled noise; no scene enters peak selection."""

import numpy as np
from bearing_estimation.audio.alignment import bandpass
from bearing_estimation.audio.waveforms import add_noise
from bearing_estimation.evaluation.maps import normalized_maps


def source_activity(reference, rate, interval_s, frame_samples, hop_samples):
    first, last = [round(s * rate) for s in interval_s]
    if not 0 <= first < last <= len(reference):
        raise ValueError("source interval outside canonical audio")
    starts = np.arange(first, last - frame_samples + 1, hop_samples)
    filtered = bandpass(reference, rate, (300, 4000))
    power = np.array([np.mean(filtered[s : s + frame_samples] ** 2) for s in starts])
    if not len(power) or not np.isfinite(power).all() or power.max() <= 0:
        raise ValueError("source interval needs finite nonzero frame power")
    active = power >= power.max() * 0.01
    sample_mask = np.zeros(last - first, dtype=bool)
    for start in starts[active] - first:
        sample_mask[start : start + frame_samples] = True
    return starts, active, sample_mask


def noisy_aligned_audio(clean, alignment, sample_mask, rate, snr_db, seed):
    """Noise is paired on the canonical source clock, within the aligned content window.

    SNR is broadband received signal / independent-channel white noise, averaged
    across channels and the union of source-active windows, including reflections.
    This controls received SNR; it does not model ambient sound or fixed SPL.
    """
    first, last = alignment["first"], alignment["last"]
    if snr_db is None:
        return clean, None
    segment = clean[first:last].T
    result = add_noise(segment, "white", snr_db, seed, rate, sample_mask)
    actual = 10 * np.log10(
        np.mean(segment[:, sample_mask] ** 2) / np.mean((result - segment)[:, sample_mask] ** 2)
    )
    audio = clean.copy()
    audio[first:last] = result.T
    return audio, float(actual)


def bearing_metrics(rows, truth_deg):
    active = np.array([r["reference_active"] in (True, "True", "true") for r in rows])
    angles = np.array([float(r["estimated_deg"]) for r in rows])
    if not active.any() or not np.isfinite(angles).all():
        raise ValueError("metrics need finite estimates and source-active frames")
    signed = (angles[active] - truth_deg + 180) % 360 - 180
    errors = np.abs(signed)
    vector = np.mean(np.exp(1j * np.deg2rad(signed)))
    return dict(
        frames=len(rows),
        active_frames=int(active.sum()),
        mae_deg=float(errors.mean()),
        p95_error_deg=float(np.percentile(errors, 95)),
        failure_over_15deg_fraction=float(np.mean(errors > 15)),
        within_10deg_fraction=float(np.mean(errors <= 10)),
        circular_bias_deg=float(np.rad2deg(np.angle(vector))),
        circular_std_deg=float(np.rad2deg(np.sqrt(-2 * np.log(np.clip(abs(vector), 1e-12, 1))))),
    )


def add_height_deltas(summaries):
    keys = ("scene", "model", "horizontal_distance_m", "azimuth_deg", "noise_seed")
    baselines = {tuple(r[k] for k in keys): r for r in summaries if r["height_offset_m"] == 0}
    for row in summaries:
        baseline = baselines[tuple(row[k] for k in keys)]
        for field in ("mae_deg", "circular_std_deg", "failure_over_15deg_fraction"):
            row["delta_" + field] = row[field] - baseline[field]
    return summaries


def paired_map_difference(simulated, recorded):
    """Compare saved maps only at identical source times, activity and directions."""
    if any(not np.array_equal(simulated[k], recorded[k]) for k in ("grid", "active", "times")):
        raise ValueError(
            "real/sim comparison requires identical source times, activity and candidate grid"
        )
    active = recorded["active"]
    if not np.any(active):
        raise ValueError("map comparison needs source-active frames")
    real_angles = recorded["grid"][recorded["scores"].argmax(axis=1)]
    sim_angles = simulated["grid"][simulated["scores"].argmax(axis=1)]
    difference = np.abs((sim_angles - real_angles + 180) % 360 - 180)[active]
    return dict(
        mean_sim_real_peak_difference_deg=float(difference.mean()),
        normalized_map_mean_absolute_difference=float(
            np.mean(
                np.abs(
                    normalized_maps(simulated["scores"])[active]
                    - normalized_maps(recorded["scores"])[active]
                )
            )
        ),
    )
