"""Acquisition levels and reference alignment without assumed microphone geometry."""

from __future__ import annotations

import numpy as np
from bearing_estimation.audio.alignment import bandpass, match_envelopes, rms_envelope


def _interval(interval_s, samples, rate, name):
    start, end = interval_s
    if not np.isfinite([start, end]).all() or not 0 <= start < end <= samples / rate:
        raise ValueError(f"{name} must be an ordered interval inside the audio duration")
    first, last = round(start * rate), round(end * rate)
    if last <= first:
        raise ValueError(f"{name} selects no samples")
    return first, last


def _dbfs(audio):
    return 20 * np.log10(np.maximum(np.sqrt(np.mean(audio**2, axis=0)), 1e-12))


def inspect_recording(
    audio,
    sample_rate_hz,
    reference,
    reference_rate_hz,
    reference_interval_s,
    background_interval_s,
    band_hz=(300, 3500),
):
    """Return a report, channel rows and plot evidence.

    The reference interval includes its own internal pauses. The selected
    recording span is a playback-window candidate, not VAD/oracle speech truth.
    Power contrast includes background in its numerator and is not clean SNR.
    """
    audio = np.asarray(audio, dtype=float)
    reference = np.asarray(reference, dtype=float)
    if audio.ndim != 2 or audio.shape[1] < 1 or not np.isfinite(audio).all():
        raise ValueError("recording must be finite [samples, channels]")
    if reference.ndim != 1 or not np.isfinite(reference).all():
        raise ValueError("reference must be finite mono audio")
    if sample_rate_hz <= 0 or reference_rate_hz <= 0:
        raise ValueError("sample rates must be positive")
    first, last = _interval(reference_interval_s, len(reference), reference_rate_hz, "reference")
    bg_first, bg_last = _interval(background_interval_s, len(audio), sample_rate_hz, "background")
    ref_segment = reference[first:last]
    band_audio = bandpass(audio, sample_rate_hz, band_hz)
    band_ref = bandpass(ref_segment, reference_rate_hz, band_hz)
    hop_s = 0.01
    recorded_env = rms_envelope(band_audio, sample_rate_hz, hop_s)
    reference_env = rms_envelope(band_ref, reference_rate_hz, hop_s)
    block, scores = match_envelopes(recorded_env, reference_env)
    start_s = block * hop_s
    end_s = start_s + len(ref_segment) / reference_rate_hz
    sig_first, sig_last = _interval((start_s, end_s), len(audio), sample_rate_hz, "aligned span")
    if bg_first < sig_last and bg_last > sig_first:
        raise ValueError("background interval overlaps the aligned playback-window candidate")
    whole = _dbfs(audio)
    playback = _dbfs(audio[sig_first:sig_last])
    background = _dbfs(audio[bg_first:bg_last])
    band_playback = _dbfs(band_audio[sig_first:sig_last])
    band_background = _dbfs(band_audio[bg_first:bg_last])
    peak = np.max(np.abs(audio), axis=0)
    clipped = np.mean(np.abs(audio) >= 0.999, axis=0)
    rows = [
        dict(
            usb_channel_one_based=i + 1,
            peak_abs=float(peak[i]),
            near_full_scale_fraction=float(clipped[i]),
            whole_rms_dbfs=float(whole[i]),
            playback_window_rms_dbfs=float(playback[i]),
            background_rms_dbfs=float(background[i]),
            band_playback_window_rms_dbfs=float(band_playback[i]),
            band_background_rms_dbfs=float(band_background[i]),
            band_power_contrast_db=float(band_playback[i] - band_background[i]),
        )
        for i in range(audio.shape[1])
    ]
    report = dict(
        sample_rate_hz=sample_rate_hz,
        channels=audio.shape[1],
        frames=len(audio),
        duration_s=len(audio) / sample_rate_hz,
        reference_interval_s=list(reference_interval_s),
        aligned_playback_window_candidate_s=[start_s, end_s],
        estimated_playback_file_origin_s=start_s - first / reference_rate_hz,
        alignment_envelope_hop_s=hop_s,
        alignment_pearson=float(scores[block]),
        alignment_note="Coarse RMS-envelope correlation candidate; inspect the plot. Not sample-accurate alignment, VAD, or a calibrated confidence.",
        background_interval_s=list(background_interval_s),
        band_hz=list(band_hz),
        band_filter="4th-order Butterworth, forward-backward zero-phase; offline diagnostic only",
        band_power_contrast_db_min_max=[
            float(np.min(band_playback - band_background)),
            float(np.max(band_playback - band_background)),
        ],
        power_note="10*log10(playback-window power / background-window power); includes background in numerator, not isolated clean-speech SNR or calibrated SPL",
        max_near_full_scale_fraction=float(clipped.max()),
        near_full_scale_threshold_abs=0.999,
        all_channels_nonzero=bool(np.all(peak > 0)),
        scope="Signal acquisition inspection only. No USB channel map, source geometry, or bearing accuracy inferred.",
    )
    evidence = dict(
        envelope_time_s=(np.arange(len(recorded_env)) + 0.5) * hop_s,
        recorded_band_envelope=recorded_env,
        reference_band_envelope=reference_env,
        correlation_start_s=np.arange(len(scores)) * hop_s,
        alignment_scores=scores,
    )
    return report, rows, evidence
