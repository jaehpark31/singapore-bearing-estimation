"""Small, paired LibriSpeech probe for a box versus an extruded L-shaped 3D room.

Both rooms have 90 m^3 volume, the same uniform wall absorption, receiver pose,
source pose, speech files, and ideal microphone coordinates. This isolates the
room outline within an order-limited image-source model; it is not a general
claim about real irregular rooms or measured reverberation.
"""

from __future__ import annotations
import csv
import json
import platform
from collections import defaultdict
from pathlib import Path
import numpy as np
import pyroomacoustics as pra
from scipy.signal import fftconvolve
from bearing_estimation.audio.waveforms import load_mono
from bearing_estimation.geometry.arrays import uma16_v2_documented, uma8_proxy
from bearing_estimation.estimators.srp import SRPPhat
from bearing_estimation.evaluation.metrics import circular_error_deg
from bearing_estimation.io.files import sha256
from bearing_estimation.acoustics.irregular import make_room, render_rirs


def first_file_per_speaker(root: Path) -> list[Path]:
    files = sorted(root.glob("audio/**/*.flac"))
    chosen: dict[str, Path] = {}
    for file in files:
        chosen.setdefault(file.parent.name, file)
    if len(chosen) < 2:
        raise ValueError("Need at least two speakers under audio/<speaker_id>/*.flac")
    return [chosen[key] for key in sorted(chosen, key=int)]


def run(args):
    fs = 48000
    frame_samples = 1920
    hop_samples = 960
    speech_samples = 2 * fs
    center = np.array([3.0, 2.0, 1.2])
    source_xyz = np.array([4.5, 1.5, 1.6])
    truth = float(
        np.degrees(np.arctan2(source_xyz[1] - center[1], source_xyz[0] - center[0])) % 360
    )
    geometries = [uma16_v2_documented(), uma8_proxy(36, seed=23)]
    estimators = {g.name: SRPPhat(g, fs, frame_samples, grid_deg=2) for g in geometries}
    files = first_file_per_speaker(args.data)
    args.output.mkdir(parents=True, exist_ok=True)
    rows = []
    room_metadata = {}
    for shape in ("box", "L"):
        (room, outline) = make_room(shape, fs, args.absorption, args.max_order)
        rirs = render_rirs(room, geometries, center, source_xyz)
        room_metadata[shape] = {
            "floor_outline_xy_m": outline,
            "height_m": 3.0,
            "volume_m3": float(room.get_volume()),
            "rir_lengths_samples_by_array": {
                name: [len(rir) for rir in tracks] for (name, tracks) in rirs.items()
            },
        }
        for path in files:
            source = load_mono(path, fs)[:speech_samples]
            if len(source) != speech_samples:
                raise ValueError(f"Insufficient speech length: {path}")
            starts = np.arange(0, speech_samples - frame_samples + 1, hop_samples)
            direct_delay = round(np.linalg.norm(source_xyz - center) / room.c * fs)
            energy = np.array(
                [
                    np.mean(
                        source[
                            max(0, start - direct_delay) : max(0, start - direct_delay)
                            + frame_samples
                        ]
                        ** 2
                    )
                    for start in starts
                ]
            )
            active = np.flatnonzero(energy >= max(float(energy.max()) * 0.01, 1e-08))
            if len(active) < args.frames_per_file:
                raise ValueError(f"Too few active windows: {path}")
            chosen = active[np.linspace(0, len(active) - 1, args.frames_per_file, dtype=int)]
            for geo in geometries:
                tracks = np.array(
                    [
                        fftconvolve(source, rir, mode="full")[:speech_samples]
                        for rir in rirs[geo.name]
                    ]
                )
                for frame_idx in chosen:
                    start = int(starts[frame_idx])
                    (estimate, confidence) = estimators[geo.name].estimate(
                        tracks[:, start : start + frame_samples]
                    )
                    rows.append(
                        {
                            "room_shape": shape,
                            "speaker_id": path.parent.name,
                            "utterance": path.name,
                            "geometry": geo.name,
                            "frame_start_s": start / fs,
                            "truth_deg": truth,
                            "estimate_deg": estimate,
                            "error_deg": circular_error_deg(estimate, truth),
                            "confidence_unvalidated": confidence,
                        }
                    )
    with (args.output / "frames.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["room_shape"], row["speaker_id"], row["geometry"]].append(row["error_deg"])
    per_speaker = [
        {
            "room_shape": shape,
            "speaker_id": speaker,
            "geometry": geometry,
            "n_correlated_frames": len(errors),
            "utterance_mae_deg": float(np.mean(errors)),
            "utterance_p90_deg": float(np.percentile(errors, 90)),
        }
        for ((shape, speaker, geometry), errors) in sorted(grouped.items())
    ]
    with (args.output / "per_speaker.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=per_speaker[0].keys())
        writer.writeheader()
        writer.writerows(per_speaker)
    summary = []
    for shape in ("box", "L"):
        for geo in geometries:
            subset = [
                r["error_deg"]
                for r in rows
                if r["room_shape"] == shape and r["geometry"] == geo.name
            ]
            means = [
                r["utterance_mae_deg"]
                for r in per_speaker
                if r["room_shape"] == shape and r["geometry"] == geo.name
            ]
            summary.append(
                {
                    "room_shape": shape,
                    "geometry": geo.name,
                    "n_speakers": len(means),
                    "n_correlated_frames": len(subset),
                    "mean_speaker_mae_deg": float(np.mean(means)),
                    "median_speaker_mae_deg": float(np.median(means)),
                    "frame_p90_deg_descriptive": float(np.percentile(subset, 90)),
                }
            )
    with (args.output / "summary.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=summary[0].keys())
        writer.writeheader()
        writer.writerows(summary)
    manifest = {
        "purpose": "functional 3D irregular-room shape probe, not final robustness evaluation",
        "data_source": "OpenSLR LibriSpeech dev-clean verified local subset",
        "speech_files_sha256": {str(p): sha256(p) for p in files},
        "room_metadata": room_metadata,
        "absorption": args.absorption,
        "max_order": args.max_order,
        "receiver_center_xyz_m": center.tolist(),
        "source_xyz_m": source_xyz.tolist(),
        "truth_azimuth_deg": truth,
        "sample_rate_hz": fs,
        "frame_ms": 40,
        "hop_ms": 20,
        "frames_per_file": args.frames_per_file,
        "frame_selection": "uniformly spaced across oracle-active windows in first 2 seconds",
        "geometries": [
            {"name": g.name, "evidence": g.evidence, "xyz_m": g.xyz_m.tolist()} for g in geometries
        ],
        "versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pyroomacoustics": pra.__version__,
        },
        "limitations": [
            "Uniform wall absorption and order-limited image-source simulation; no measured RT60.",
            "One receiver/source pose, no additive noise or occlusion, eight selected utterances.",
            "Ideal omnidirectional microphones; UMA-8 geometry is an assumed seven-mic ring.",
            "Frame quantiles are descriptive; neighboring windows are correlated.",
        ],
    }
    (args.output / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    for row in summary:
        print(row)


def configure_parser(parser):
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--absorption", type=float, default=0.35)
    parser.add_argument("--max-order", type=int, default=2)
    parser.add_argument("--frames-per-file", type=int, default=15)
    return parser
