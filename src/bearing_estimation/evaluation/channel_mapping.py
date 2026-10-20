"""Channel power evidence for a separately labelled physical-microphone probe."""

import numpy as np
from bearing_estimation.audio.alignment import bandpass


def channel_power_evidence(audio, rate, interval_s, band_hz=(300, 3500)):
    """Rank observed channels without using the physical target to choose a winner.

    The upper quartile of frame energy is a diagnostic selection, not VAD.
    These levels and winner counts are not direction accuracy or confidence.
    """
    audio = np.asarray(audio, dtype=float)
    if (
        audio.ndim != 2
        or audio.shape[1] < 2
        or not np.isfinite(audio).all()
        or not np.isfinite(rate)
        or rate <= 0
    ):
        raise ValueError("probe audio must be finite [samples, channels] with a positive rate")
    a, b = interval_s
    if not np.isfinite([a, b]).all() or not 0 <= a < b <= len(audio) / rate:
        raise ValueError("probe interval must lie inside the recording")
    first, last = round(a * rate), round(b * rate)
    size, hop = round(0.04 * rate), round(0.02 * rate)
    if size < 1 or hop < 1 or last - first < size:
        raise ValueError("probe interval must contain at least one 40 ms frame")
    filtered = bandpass(audio, rate, band_hz)
    starts = np.arange(first, last - size + 1, hop)
    powers = np.array([np.mean(filtered[s : s + size] ** 2, axis=0) for s in starts])
    frame_energy = powers.mean(axis=1)
    selected = frame_energy >= np.percentile(frame_energy, 75)
    winners = np.argmax(powers, axis=1) + 1
    levels = 10 * np.log10(np.maximum(np.mean(filtered[first:last] ** 2, axis=0), 1e-24))
    order = np.argsort(levels)[::-1]
    dominant = int(order[0]) + 1
    summary = dict(
        dominant_usb_channel_one_based=dominant,
        runner_up_usb_channel_one_based=int(order[1]) + 1,
        top_two_margin_db=float(levels[order[0]] - levels[order[1]]),
        selected_frames=int(selected.sum()),
        selected_winner_fraction=float(np.mean(winners[selected] == dominant)),
        selected_winner_counts={
            str(int(channel)): int(np.sum(winners[selected] == channel))
            for channel in np.unique(winners[selected])
        },
        band_hz=list(band_hz),
        frame_samples=size,
        hop_samples=hop,
        selection="Upper quartile by mean band power across all channels; not VAD",
    )
    frames = [
        dict(
            frame_center_s=float((start + size / 2) / rate),
            winner_usb_channel_one_based=int(winner),
            selected=bool(flag),
        )
        for start, winner, flag in zip(starts, winners, selected)
    ]
    return summary, frames, levels


def summarize_mapping(probes, expected_labels=range(1, 17)):
    """Report missing/duplicate targets and conflicting winners without filling gaps."""
    expected = set(expected_labels)
    labels = [row["physical_mic_label"] for row in probes]
    if len(labels) != len(set(labels)) or set(labels) - expected:
        raise ValueError("physical probe labels must be distinct and in the expected layout")
    winners = [row["dominant_usb_channel_one_based"] for row in probes]
    conflicts = sorted({channel for channel in winners if winners.count(channel) > 1})
    return dict(
        observed_positions=len(probes),
        missing_physical_mic_labels=sorted(expected - set(labels)),
        conflicting_usb_channels_one_based=conflicts,
        positions_with_review_flags=[
            row["physical_mic_label"] for row in probes if row["review_flags"]
        ],
        one_to_one_complete=set(labels) == expected
        and len(winners) == len(set(winners))
        and set(winners) == expected,
        mapping_confirmed=False,
        note="Numerical evidence only. Review the physical labels, alignment, levels and plots before separately accepting a geometry. No automatic confirmation or angular accuracy evaluation.",
    )
