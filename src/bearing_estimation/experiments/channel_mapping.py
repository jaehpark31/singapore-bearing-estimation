"""Inspect explicitly labelled near-source channel probes without automatic confirmation."""

import json
from pathlib import Path
import numpy as np
from bearing_estimation.evaluation.channel_mapping import channel_power_evidence, summarize_mapping
from bearing_estimation.evaluation.recording import inspect_recording
from bearing_estimation.io.files import sha256
from bearing_estimation.io.recordings import read_recording
from bearing_estimation.io.tables import write_csv
from bearing_estimation.visualization.channel_mapping import plot_channel_mapping


def configure_parser(parser):
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)


def run(args):
    manifest = json.loads(args.manifest.read_text())
    inputs = manifest["probes"]
    labels = [row["physical_mic_label"] for row in inputs]
    if (
        not inputs
        or any(type(label) is not int or not 1 <= label <= 16 for label in labels)
        or len(labels) != len(set(labels))
    ):
        raise ValueError("manifest probes require distinct physical_mic_label integers 1..16")
    reference_path = Path(manifest["reference_wav"])
    reference, reference_rate = read_recording(reference_path)
    if reference.shape[1] != 1:
        raise ValueError("channel probe reference must be mono")
    band_hz = tuple(manifest.get("band_hz", [300, 3500]))
    probes, frames, levels, traces = [], [], [], []
    for item in sorted(inputs, key=lambda row: row["physical_mic_label"]):
        wav = Path(item["wav"])
        audio, rate = read_recording(wav)
        if audio.shape[1] != 16:
            raise ValueError(f"expected all 16 original channels: {wav}")
        report, _, evidence = inspect_recording(
            audio,
            rate,
            reference[:, 0],
            reference_rate,
            item["reference_interval_s"],
            item["background_interval_s"],
            band_hz,
        )
        power, frame_rows, channel_levels = channel_power_evidence(
            audio, rate, report["aligned_playback_window_candidate_s"], band_hz
        )
        flags = []
        if report["alignment_pearson"] < 0.65:
            flags.append("weak_reference_alignment")
        if power["top_two_margin_db"] < 3:
            flags.append("small_channel_level_margin")
        if power["selected_winner_fraction"] < 0.9:
            flags.append("inconsistent_selected_frame_winners")
        if report["max_near_full_scale_fraction"] > 0:
            flags.append("near_full_scale_samples")
        if not report["all_channels_nonzero"]:
            flags.append("zero_channel")
        capture_report = Path(item["capture_report"])
        capture = json.loads(capture_report.read_text())
        if (
            capture["sample_rate_hz"] != rate
            or capture["channels"] != audio.shape[1]
            or capture["frames"] != len(audio)
        ):
            raise ValueError(f"capture report dimensions disagree with WAV: {wav}")
        if capture["portaudio_status"]:
            flags.append("reported_stream_error")
        if item.get("partial_reference", False):
            flags.append("partial_reference_requires_review")
        probe = dict(
            physical_mic_label=item["physical_mic_label"],
            **power,
            duration_s=len(audio) / rate,
            sample_rate_hz=rate,
            alignment_pearson=report["alignment_pearson"],
            playback_interval_s=report["aligned_playback_window_candidate_s"],
            reference_interval_s=item["reference_interval_s"],
            background_interval_s=item["background_interval_s"],
            max_near_full_scale_fraction=report["max_near_full_scale_fraction"],
            portaudio_status=capture["portaudio_status"],
            review_flags=flags,
            note=item.get("note", ""),
            wav=str(wav),
            wav_sha256=sha256(wav),
            capture_report=str(capture_report),
            capture_report_sha256=sha256(capture_report),
        )
        probes.append(probe)
        frames.extend(
            dict(physical_mic_label=item["physical_mic_label"], **row) for row in frame_rows
        )
        levels.append(channel_levels)
        traces.append(evidence)
    summary = summarize_mapping(probes)
    args.output.mkdir(parents=True, exist_ok=True)
    write_csv(args.output / "probes.csv", probes)
    write_csv(args.output / "frames.csv", frames)
    np.savez_compressed(
        args.output / "channel_levels.npz",
        physical_mic_labels=np.array([row["physical_mic_label"] for row in probes]),
        usb_channels_one_based=np.arange(1, 17),
        band_rms_dbfs=np.array(levels),
    )
    (args.output / "report.json").write_text(
        json.dumps(
            dict(
                summary=summary,
                probes=probes,
                input_manifest=str(args.manifest),
                input_manifest_sha256=sha256(args.manifest),
                reference_wav=str(reference_path),
                reference_sha256=sha256(reference_path),
                band_hz=list(band_hz),
                review_thresholds_note="Heuristics only: envelope r <0.65, top-two gap <3 dB, selected-frame winner fraction <0.9. Not confidence or accuracy thresholds.",
            ),
            indent=2,
        )
        + "\n"
    )
    plot_channel_mapping(probes, np.array(levels), traces, args.output)
    print(json.dumps(summary, indent=2))
