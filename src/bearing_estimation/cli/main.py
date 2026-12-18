"""The public command interface. Run from the repository root."""

from __future__ import annotations
import argparse
import os
from pathlib import Path


def parser():
    root = argparse.ArgumentParser(description="Microphone-array bearing estimation with PhaseNet")
    root.add_argument("--version", action="version", version="%(prog)s 0.1.0")
    sub = root.add_subparsers(dest="command", required=True)
    from bearing_estimation.experiments import (
        heatmap_dataset,
        live_bearing,
        phase_training,
        rir_dataset,
        rir_render,
    )

    for name, module in [
        ("rir-dataset", rir_dataset),
        ("render-rir", rir_render),
        ("build-heatmaps", heatmap_dataset),
        ("train-phase-net", phase_training),
        ("live-bearing", live_bearing),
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
