"""Stream bearing estimates from the connected UMA-16 (or a recording replayed as a stream).

capture (``io/audio_stream``) → ``estimators/streaming.BearingStream`` → ``estimates.csv``

The one input device whose name contains ``--input-device`` is read in 20 ms blocks (all its
channels, 48 kHz float32), or ``--wav`` in the same blocks; the network reads the channels
``--array-geometry`` names (``usb_channels_one_based``), in its order. ``BearingStream`` keeps
the training features of the latest ``--clip-frames`` frames (0.52 s) up to date frame by frame
and, every ``--update-s`` (default: every 20 ms hop), estimates the window when at least
``--min-active`` of its frames are ``--gate-db`` above the noise floor; ``--min-active 0``
estimates every window. ``--tta`` averages the eight D4 symmetries (about 7× the network time).

Azimuths are in the array frame (UMA-16: +x front, opposite the USB extension; +y left;
counter-clockwise from +x). Writes ``estimates.csv`` (every estimate, flushed per row),
``summary.json`` and, with ``--save-audio``, ``recording.wav`` (PCM_24, every device channel),
which ``--wav`` replays. Prints the latest estimate every ``--print-s``. Stops after
``--seconds``, at the end of ``--wav`` or on Ctrl-C.

``--viz`` opens a browser window (``visualization/live_view``): the estimates drawn over the array
in a 3D open space. Takes of audio and screen start and stop on demand (the window's button or
``R``, or Enter in the terminal; ``q`` quits) into ``takes/take-NNN/``; a ``--wav`` replay is then
paced to real time.
"""

from __future__ import annotations
import csv
import json
import time
from pathlib import Path
import numpy as np

RATE_HZ = 48000
HOP_SAMPLES = 960


def configure_parser(parser):
    parser.add_argument("--checkpoint", type=Path, required=True, help="train-phase-net model.pt")
    parser.add_argument(
        "--array-geometry", type=Path, required=True, help="calibration geometry.json"
    )
    parser.add_argument("--wav", type=Path, help="replay this multichannel WAV instead of a device")
    parser.add_argument(
        "--input-device", default="UMA16", help="unique substring of the input device's name"
    )
    parser.add_argument(
        "--input-latency", choices=("high", "low"), default="high", help="PortAudio input latency"
    )
    parser.add_argument("--seconds", type=float, help="stop after this much audio")
    parser.add_argument("--update-s", type=float, default=0.02, help="time between estimates")
    parser.add_argument("--clip-frames", type=int, default=25)
    parser.add_argument("--min-active", type=float, default=0.6)
    parser.add_argument("--gate-db", type=float, default=6.0)
    parser.add_argument("--floor-s", type=float, default=10.0)
    parser.add_argument("--floor-percentile", type=float, default=10.0)
    parser.add_argument("--min-score", type=float, default=0.0)
    parser.add_argument("--half-life-s", type=float, default=0.5)
    parser.add_argument("--reset-s", type=float, default=1.5)
    parser.add_argument("--tta", action="store_true", help="average the eight D4 symmetries")
    parser.add_argument("--device", default="auto", help="torch device: auto, cuda or cpu")
    parser.add_argument("--save-audio", action="store_true", help="keep the raw capture")
    parser.add_argument("--print-s", type=float, default=0.2, help="time between printed lines")
    parser.add_argument("--quiet", action="store_true", help="do not print estimates")
    parser.add_argument(
        "--viz", action="store_true", help="3D browser view with on-demand audio+screen takes"
    )
    parser.add_argument("--viz-port", type=int, default=8765, help="first port to try for --viz")
    parser.add_argument(
        "--no-browser", action="store_true", help="with --viz, print the URL instead of opening it"
    )
    parser.add_argument("--output", type=Path, required=True)


def run(args):
    import soundfile as sf
    import torch
    from bearing_estimation.estimators.phase_inference import PhaseNetEstimator
    from bearing_estimation.estimators.streaming import ROW_FIELDS, BearingStream
    from bearing_estimation.io.audio_stream import LiveSource, WavSource
    from bearing_estimation.io.recordings import read_channel_geometry

    device = args.device
    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    if args.wav:
        source = WavSource(args.wav, HOP_SAMPLES)
    else:
        source = LiveSource(args.input_device, RATE_HZ, HOP_SAMPLES, args.input_latency)
    if source.rate_hz != RATE_HZ:
        raise ValueError(f"{source.name}: {source.rate_hz} Hz; the network needs {RATE_HZ} Hz")
    (geometry, channels, _) = read_channel_geometry(args.array_geometry, source.channels)
    estimator = PhaseNetEstimator(args.checkpoint, geometry.xyz_m, device, tta=args.tta)
    stream = BearingStream(
        estimator,
        channels,
        clip_frames=args.clip_frames,
        update_s=args.update_s,
        min_active=args.min_active,
        gate_db=args.gate_db,
        floor_s=args.floor_s,
        floor_percentile=args.floor_percentile,
        min_score=args.min_score,
        half_life_s=args.half_life_s,
        reset_s=args.reset_s,
    )
    stream.warm_up()
    args.output.mkdir(parents=True, exist_ok=True)
    view = None
    if args.viz:
        from bearing_estimation.estimators.phase_net import PATH_CLASSES
        from bearing_estimation.visualization.live_view import LiveView

        view = LiveView(
            mics_xyz=geometry.xyz_m,
            mic_labels=(channels + 1).tolist(),
            azimuth_deg=estimator.azimuth_deg,
            path_classes=PATH_CLASSES,
            takes_dir=args.output / "takes",
            rate_hz=RATE_HZ,
            row_fields=ROW_FIELDS,
            info=dict(
                source=source.name,
                arch=estimator.arch,
                checkpoint=args.checkpoint.parent.name,
                update_ms=stream.every * stream.hop_s * 1000,
            ),
            port=args.viz_port,
            open_browser=not args.no_browser,
        )
        view.start()
    recording = None
    if args.save_audio:
        recording = sf.SoundFile(
            args.output / "recording.wav", "w", RATE_HZ, source.channels, subtype="PCM_24"
        )
    table = open(args.output / "estimates.csv", "w", newline="")
    writer = csv.DictWriter(table, fieldnames=ROW_FIELDS)
    writer.writeheader()
    limit = None if args.seconds is None else round(args.seconds * RATE_HZ)
    samples = 0
    printed_s = -np.inf
    if not args.quiet:
        print(
            f"{source.name}: {len(channels)} of {source.channels} channels, {estimator.arch} on "
            f"{device}{' with D4 TTA' if args.tta else ''}, an estimate every "
            f"{stream.every * stream.hop_s * 1000:.0f} ms when active; Ctrl-C stops",
            flush=True,
        )
    began = time.perf_counter()
    try:
        for block in source.blocks():
            if limit is not None:
                block = block[: limit - samples]
            if view is not None:
                if args.wav:  # replay at the speed it was recorded
                    time.sleep(
                        max(0.0, began + (samples + len(block)) / RATE_HZ - time.perf_counter())
                    )
                # capture time of the block's first sample: arrival − block − input buffering
                first = time.time() - len(block) / RATE_HZ - (source.input_latency_s or 0.0)
                view.on_block(block, samples / RATE_HZ, first)
            samples += len(block)
            if recording is not None:
                recording.write(block)
            estimate = stream.push(block)
            if view is not None:
                view.on_estimate(estimate)
                view.on_status(
                    samples / RATE_HZ,
                    stream.levels[-1] if stream.levels else float("nan"),
                    stream.gate.floor_db,
                )
                if view.quit_requested:
                    break
            if estimate is not None:
                writer.writerow(estimate.row())
                table.flush()
                if not args.quiet and estimate.t_s - printed_s >= args.print_s:
                    printed_s = estimate.t_s
                    print(
                        f"{estimate.t_s:8.2f} s  bearing {estimate.azimuth_deg:5.0f}°  tracked "
                        f"{estimate.tracked_deg:5.0f}°  score {estimate.score:.2f}  active "
                        f"{estimate.active_fraction:4.0%}  {estimate.path_class:>15}  "
                        f"{estimate.latency_ms:5.1f} ms",
                        flush=True,
                    )
            if limit is not None and samples >= limit:
                break
    except KeyboardInterrupt:
        pass
    finally:
        table.close()
        if recording is not None:
            recording.close()
        if view is not None:
            view.close()
    latencies = stream.latencies_ms
    summary = dict(
        source=source.name,
        device_channels=source.channels,
        geometry_channels_one_based=(channels + 1).tolist(),
        checkpoint=str(args.checkpoint),
        arch=estimator.arch,
        parameters=estimator.parameters,
        torch_device=device,
        tta=args.tta,
        update_ms=stream.every * stream.hop_s * 1000,
        input_latency_ms=None if source.input_latency_s is None else source.input_latency_s * 1000,
        audio_s=samples / RATE_HZ,
        wall_s=time.perf_counter() - began,
        frames=stream.frames,
        windows=stream.windows,
        estimates=stream.estimates,
        input_overflows=source.overflows,
        latency_ms_median=float(np.median(latencies)) if latencies else None,
        latency_ms_p95=float(np.percentile(latencies, 95)) if latencies else None,
        final_floor_db=stream.gate.floor_db,
    )
    if view is not None:
        summary["takes"] = view.summary()
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    if not args.quiet:
        print(json.dumps(summary, indent=2))
