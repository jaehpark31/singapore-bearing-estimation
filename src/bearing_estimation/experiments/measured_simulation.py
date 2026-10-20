"""Render an unchanged mono WAV at explicit array/source coordinates in a measured room."""

import json
from pathlib import Path
import numpy as np
import soundfile as sf
from bearing_estimation.acoustics.measured import render_measured_room
from bearing_estimation.io.files import sha256
from bearing_estimation.io.recordings import read_recording, read_channel_geometry


def configure_parser(parser):
    parser.add_argument("--source-wav", type=Path, required=True)
    parser.add_argument("--geometry", type=Path, required=True)
    parser.add_argument("--room-m", type=float, nargs=3, required=True)
    parser.add_argument("--array-center-m", type=float, nargs=3, required=True)
    parser.add_argument("--array-yaw-deg", type=float, required=True)
    parser.add_argument("--source-position-m", type=float, nargs=3, required=True)
    parser.add_argument(
        "--absorption",
        type=float,
        required=True,
        help="Assumed uniform wall energy absorption in [0,1]; not inferred from room dimensions",
    )
    parser.add_argument("--max-order", type=int, required=True)
    parser.add_argument("--speed-of-sound-m-s", type=float, default=343)
    parser.add_argument("--label", required=True)
    parser.add_argument("--output", type=Path, required=True)


def run(args):
    source, rate = read_recording(args.source_wav)
    if source.shape[1] != 1:
        raise ValueError("use the canonical mono WAV; no automatic mixing or normalization")
    geometry_data = json.loads(args.geometry.read_text())
    channels = geometry_data["usb_channels_one_based"]
    geometry, _, geometry_metadata = read_channel_geometry(args.geometry, len(channels))
    if channels != list(range(1, len(channels) + 1)):
        raise ValueError("simulation requires complete geometry in original USB order 1..N")
    audio, pose = render_measured_room(
        geometry,
        source[:, 0],
        rate,
        args.room_m,
        args.array_center_m,
        args.array_yaw_deg,
        args.source_position_m,
        args.absorption,
        args.max_order,
        args.speed_of_sound_m_s,
    )
    if not np.isfinite(audio).all():
        raise ValueError("simulated recording is nonfinite")
    args.output.mkdir(parents=True, exist_ok=True)
    # FLOAT preserves the unnormalized simulation gain, including values outside [-1,1].
    wav = args.output / "recording.wav"
    sf.write(wav, audio, rate, subtype="FLOAT")
    manifest = dict(
        kind="measured_pose_simulation",
        label=args.label,
        source_wav=str(args.source_wav),
        source_sha256=sha256(args.source_wav),
        geometry_file=str(args.geometry),
        geometry_sha256=sha256(args.geometry),
        geometry=geometry_metadata,
        pose=pose,
        recording=str(wav),
        recording_sha256=sha256(wav),
        output_format="32-bit float WAV, original USB geometry order; no output normalization or clipping",
        peak_abs=float(np.max(np.abs(audio))),
        scope="Simulation from supplied pose and explicit acoustic assumptions; not a claim that real room, speaker or microphone responses are matched",
    )
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(
        json.dumps(
            dict(recording=str(wav), frames=len(audio), channels=audio.shape[1], pose=pose),
            indent=2,
        )
    )
