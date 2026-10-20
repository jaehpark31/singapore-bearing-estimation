"""Estimate horizontal PRA bearings from a recorded WAV and explicit channel geometry."""

import json
from pathlib import Path
import numpy as np
import soundfile as sf
from bearing_estimation.evaluation.recorded_bearing import estimate_recorded_frames
from bearing_estimation.io.files import sha256
from bearing_estimation.io.recordings import read_channel_geometry, read_recording
from bearing_estimation.io.tables import write_csv


def configure_parser(parser):
    parser.add_argument("--wav", type=Path, required=True)
    parser.add_argument("--geometry", type=Path, required=True)
    parser.add_argument("--allow-provisional-geometry", action="store_true")
    parser.add_argument("--interval-s", type=float, nargs=2, required=True)
    parser.add_argument("--background-interval-s", type=float, nargs=2, required=True)
    parser.add_argument(
        "--method", choices=["pra", "baseline", "mel_hard", "mel_soft"], default="pra"
    )
    parser.add_argument("--window-ms", type=float, default=40)
    parser.add_argument("--hop-ms", type=float, default=20)
    parser.add_argument("--grid-deg", type=float, default=2)
    parser.add_argument("--band-hz", type=float, nargs=2, default=(300, 4000))
    parser.add_argument("--energy-gate-db", type=float, default=6)
    parser.add_argument(
        "--illustrative-azimuth-deg",
        type=float,
        required=True,
        help="Schematic scene placement only; not truth or a calibration input",
    )
    parser.add_argument("--approx-distance-m", type=float, required=True)
    parser.add_argument("--placement-description", required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--output", type=Path, required=True)


def run(args):
    if (
        not np.isfinite([args.illustrative_azimuth_deg, args.approx_distance_m]).all()
        or args.approx_distance_m <= 0
    ):
        raise ValueError("illustrative direction must be finite and approximate distance positive")
    audio, rate = read_recording(args.wav)
    geometry, columns, metadata = read_channel_geometry(
        args.geometry, audio.shape[1], args.allow_provisional_geometry
    )
    selected = audio[:, columns]
    rows, scores, grid, summary, analysis = estimate_recorded_frames(
        selected,
        rate,
        geometry,
        args.interval_s,
        args.background_interval_s,
        args.method,
        args.window_ms,
        args.hop_ms,
        args.grid_deg,
        tuple(args.band_hz),
        args.energy_gate_db,
    )
    args.output.mkdir(parents=True, exist_ok=True)
    write_csv(args.output / "frames.csv", rows)
    np.savez_compressed(args.output / "maps.npz", grid_deg=grid, scores=scores)
    # Save a listening preview, separately from the unchanged numerical input.
    start, end = [round(t * rate) for t in analysis["interval_s"]]
    clip = selected[start:end]
    channel = int(np.argmax(np.mean(clip**2, axis=0)))
    peak = float(np.max(np.abs(clip[:, channel])))
    gain = 0.8 / peak if peak > 0 else 1
    sf.write(args.output / "preview_mono.wav", clip[:, channel] * gain, rate, subtype="PCM_16")
    azimuth = args.illustrative_azimuth_deg % 360
    angle = np.deg2rad(azimuth)
    manifest = dict(
        kind="recorded_bearing",
        schema_version=1,
        label=args.label,
        source_recording=str(args.wav),
        source_recording_sha256=sha256(args.wav),
        geometry_file=str(args.geometry),
        geometry_sha256=sha256(args.geometry),
        geometry=metadata,
        analysis=analysis,
        summary=summary,
        scene=dict(
            coordinates="Local metres; +x front opposite USB, +y left, +z up; mic plane z=0",
            illustrative_azimuth_deg=azimuth,
            approximate_distance_m=args.approx_distance_m,
            placement_description=args.placement_description,
            source_position_local_m=[
                args.approx_distance_m * np.cos(angle),
                args.approx_distance_m * np.sin(angle),
                0,
            ],
            placement_evidence="Approximate handheld placement; exact direction and uncertainty unknown. Coordinates for schematic display only, same-height z=0 assumption. Not measured room coordinates.",
            measured_bearing_deg=None,
            use="qualitative function check; excluded from quantitative calibration and accuracy evaluation",
        ),
        preview=dict(
            file="preview_mono.wav",
            usb_channel_one_based=int(columns[channel]) + 1,
            gain=gain,
            note="Peak-normalized mono for listening; not numerical input or calibrated level",
            duration_s=len(clip) / rate,
        ),
    )
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    print("Saved recorded bearings:", args.output)
