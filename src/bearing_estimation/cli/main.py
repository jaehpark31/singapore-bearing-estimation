"""The public command interface. Run from the repository root."""

from __future__ import annotations
import argparse
import json
import os
from pathlib import Path


def parser():
    root = argparse.ArgumentParser(description="Reproducible pyroomacoustics bearing experiments")
    root.add_argument("--version", action="version", version="%(prog)s 0.1.0")
    sub = root.add_subparsers(dest="command", required=True)
    from bearing_estimation.experiments import (
        static,
        scenes,
        dynamic,
        interferer,
        room_shape,
        paired_static,
        recording,
        recorded_bearing,
        channel_mapping,
        measured_simulation,
        fixed_comparison,
        recorded_dataset,
        dataset_analysis,
        dataset_figures,
        height_sensitivity,
        height_figures,
        height_comparison,
        height_capture,
        height_capture_figures,
        rir_dataset,
        rir_render,
        heatmap_dataset,
        phase_training,
    )

    for name, module in [
        ("static", static),
        ("dynamic", dynamic),
        ("interferer", interferer),
        ("room-shape", room_shape),
        ("paired-static", paired_static),
        ("scenes", scenes),
        ("inspect-recording", recording),
        ("estimate-recording", recorded_bearing),
        ("inspect-channel-map", channel_mapping),
        ("simulate-measured", measured_simulation),
        ("compare-fixed-recordings", fixed_comparison),
        ("recorded-dataset", recorded_dataset),
        ("analyze-recorded-dataset", dataset_analysis),
        ("plot-recorded-dataset", dataset_figures),
        ("height-sensitivity", height_sensitivity),
        ("plot-height-sensitivity", height_figures),
        ("compare-height-recordings", height_comparison),
        ("analyze-height-recordings", height_capture),
        ("plot-height-recordings", height_capture_figures),
        ("rir-dataset", rir_dataset),
        ("render-rir", rir_render),
        ("build-heatmaps", heatmap_dataset),
        ("train-phase-net", phase_training),
    ]:
        command = sub.add_parser(name, help=(module.__doc__ or "").splitlines()[0])
        module.configure_parser(command)
        command.set_defaults(handler=module.run)
    command = sub.add_parser("verify-data", help="Check every fixture hash and native audio format")
    command.add_argument(
        "--data", type=Path, default=Path("data/simulation/librispeech_dev_clean_subset")
    )
    command = sub.add_parser(
        "restore-data", help="Restore the pinned fixture from a local dev-clean archive"
    )
    command.add_argument(
        "--data", type=Path, default=Path("data/simulation/librispeech_dev_clean_subset")
    )
    command.add_argument("--archive", type=Path, required=True)
    command = sub.add_parser("compare", help="Compare numeric CSV evidence, excluding timings")
    command.add_argument("--expected", type=Path, required=True)
    command.add_argument("--actual", type=Path, required=True)
    command.add_argument("--keys", nargs="+")
    command.add_argument("--fields", nargs="+")
    command.add_argument("--atol", type=float, default=1e-10)
    command.add_argument("--allow-subset", action="store_true")
    from bearing_estimation.visualization import plots, scene, hardware_replay
    from bearing_estimation.evaluation import temporal, latency

    for name, module in [
        ("plot", plots),
        ("animate", scene),
        ("temporal", temporal),
        ("latency", latency),
        ("replay-recordings", hardware_replay),
    ]:
        command = sub.add_parser(name, help=(module.__doc__ or "").splitlines()[0])
        module.configure_parser(command)
        command.set_defaults(handler=module.run)
    return root


def main(argv=None):
    os.environ.setdefault("MPLCONFIGDIR", str(Path.cwd() / ".mplconfig"))
    command_parser = parser()
    args = command_parser.parse_args(argv)
    try:
        if args.command == "verify-data":
            from bearing_estimation.io.dataset import verify_data

            print(json.dumps(verify_data(args.data), indent=2))
        elif args.command == "restore-data":
            from bearing_estimation.io.dataset import restore_data

            print(json.dumps(restore_data(args.data, args.archive), indent=2))
        elif args.command == "compare":
            from bearing_estimation.evaluation.compare import compare_csv

            print(
                json.dumps(
                    compare_csv(
                        args.expected,
                        args.actual,
                        args.keys,
                        args.fields,
                        args.atol,
                        args.allow_subset,
                    ),
                    indent=2,
                )
            )
        else:
            for name in (
                "max_speakers",
                "max_speech_files",
                "max_frames_per_case",
                "max_frames_per_scene",
                "frames_per_case",
                "frames_per_file",
                "limit_conditions",
            ):
                value = getattr(args, name, None)
                if value is not None and value <= 0:
                    raise ValueError(f"--{name.replace('_', '-')} must be positive")
            output = args.output.resolve()
            project = Path.cwd().resolve()
            if not output.is_relative_to(project / "outputs"):
                raise ValueError(
                    "Use a new outputs/<experiment>/<run> directory; source/data/results are protected"
                )
            if output.exists() and any(output.iterdir()):
                raise ValueError("Output directory is not empty; choose a new run ID")
            from bearing_estimation.io.provenance import capture_identity, finalize_run

            identity = capture_identity(project)
            args.handler(args)
            finalize_run(output, project, vars(args), identity)
    except (ValueError, FileNotFoundError) as error:
        command_parser.exit(2, f"Error: {error}\n")


if __name__ == "__main__":
    main()
