"""Inspect a recorded WAV against a playback reference without assuming a USB channel map."""

import json
from pathlib import Path
import numpy as np
from bearing_estimation.evaluation.recording import inspect_recording
from bearing_estimation.io.files import sha256
from bearing_estimation.io.recordings import read_recording
from bearing_estimation.io.tables import write_csv
from bearing_estimation.visualization.recording import plot_inspection


def configure_parser(parser):
    parser.add_argument("--wav", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--reference-interval-s", type=float, nargs=2, required=True)
    parser.add_argument("--background-interval-s", type=float, nargs=2, required=True)
    parser.add_argument("--band-hz", type=float, nargs=2, default=(300, 3500))
    parser.add_argument("--output", type=Path, required=True)


def run(args):
    audio, rate = read_recording(args.wav)
    reference, ref_rate = read_recording(args.reference)
    if reference.shape[1] != 1:
        raise ValueError("playback reference must be mono; do not silently mix its channels")
    report, rows, evidence = inspect_recording(
        audio,
        rate,
        reference[:, 0],
        ref_rate,
        args.reference_interval_s,
        args.background_interval_s,
        tuple(args.band_hz),
    )
    report["inputs"] = dict(
        recording=str(args.wav),
        recording_sha256=sha256(args.wav),
        playback_reference=str(args.reference),
        playback_reference_sha256=sha256(args.reference),
    )
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    write_csv(args.output / "channels.csv", rows)
    np.savez_compressed(args.output / "alignment.npz", **evidence)
    plot_inspection(report, rows, evidence, args.output / "inspection.png")
    print(json.dumps(report, indent=2))
    print("Saved inspection:", args.output)
