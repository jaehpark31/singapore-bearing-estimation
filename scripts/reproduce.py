"""Execute the historical numerical suites and write a keyed comparison report."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import platform
import subprocess
import sys
from pathlib import Path

from bearing_estimation.evaluation.compare import compare_csv
from bearing_estimation.io.files import sha256


ROOT = Path(__file__).resolve().parents[1]
DATA = "data/fixtures/librispeech_dev_clean_subset/audio/**/*.flac"


def run_command(arguments):
    command = [sys.executable, "-m", "bearing_estimation", *map(str, arguments)]
    print("Running", " ".join(map(str, arguments)), flush=True)
    subprocess.run(command, cwd=ROOT, check=True)


def validate_existing(output):
    checks = []

    def compare(name, expected, actual, fields=None, keys=None):
        result = compare_csv(ROOT / expected, actual, fields=fields, keys=keys)
        checks.append(
            dict(
                name=name,
                expected=expected,
                actual=str(actual.relative_to(ROOT)),
                expected_sha256=sha256(ROOT / expected),
                actual_sha256=sha256(actual),
                **result,
            )
        )

    pairs = [
        ("static", "v2/libri_pilot_24utt"),
        ("geometry-sensitivity", "v2/geometry_sensitivity_24utt"),
        ("geometry-mismatch", "v2/geometry_mismatch_24utt"),
        ("dynamic", "v2/dynamic_pilot"),
        ("dynamic-diversity", "v2/dynamic_diversity_8sp"),
        ("room-shape", "v2/room_shape_probe"),
        ("paired-meeting", "meeting/static_paired"),
        ("paired-mel", "mel/static_paired"),
    ]
    for name, source in pairs:
        compare(name, f"snapshots/{source}/frames.csv", output / name / "frames.csv")
    compare(
        "interferer",
        "snapshots/v2/interferer_pilot/frames.csv",
        output / "interferer/frames.csv",
        fields=[
            "clean_estimate_deg",
            "mixed_estimate_deg",
            "clean_target_error_deg",
            "mixed_target_error_deg",
            "mixed_interferer_error_deg",
            "mixed_srp_confidence",
        ],
    )
    for folder in sorted((output / "scenes-mel").iterdir()):
        if folder.is_dir():
            compare(
                "mel-scene/" + folder.name,
                f"snapshots/mel/scene_paired/{folder.name}/frames.csv",
                folder / "frames.csv",
            )
    for folder in sorted((output / "scenes-meeting").iterdir()):
        if not folder.is_dir():
            continue
        prefix, scene = folder.name.split("mic_", 1)
        if scene == "L_room":
            original = "L_dynamic"
        elif "_fixed_" in scene:
            original = (
                "fixed_source_uma16/uma16_" if prefix == "16" else "fixed_source_suite/"
            ) + scene
        else:
            original = "scene_suite/" + scene
        compare(
            "pra-scene/" + folder.name,
            f"snapshots/meeting/{original}/frames.csv",
            folder / "frames.csv",
            fields=["estimated_deg", "truth_deg"],
        )
    for interval in (100, 50, 25):
        folder = output / f"convergence-{interval}ms"
        if folder.exists():
            compare(
                f"convergence-{interval}ms",
                f"snapshots/v2/dynamic_convergence_{interval}ms/frames.csv",
                folder / "frames.csv",
            )
    if (output / "temporal").exists():
        compare(
            "temporal",
            "snapshots/meeting/temporal_map_probe/frames.csv",
            output / "temporal/frames.csv",
            keys=["scene", "frame_index", "history_maps"],
            fields=["estimated_deg", "truth_deg", "error_deg"],
        )
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--compare-only", action="store_true")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to(ROOT / "outputs"):
        parser.error("--output must be under the repository's outputs/")
    if not args.compare_only:
        if output.exists() and any(output.iterdir()):
            parser.error("Choose a new output root")
        commands = [
            [
                "static",
                "--conditions",
                "configs/conditions_pilot.json",
                "--speech-glob",
                DATA,
                "--uma8-radius-mm",
                "30",
                "36",
                "42",
                "--output",
                output / "static",
            ],
            *[
                [
                    "static",
                    "--conditions",
                    "configs/conditions_geometry_sensitivity.json",
                    "--speech-glob",
                    DATA,
                    "--uma8-radius-mm",
                    "30",
                    "36",
                    "42",
                    "--uma8-angular-jitter-deg",
                    "0",
                    "5",
                    "10",
                    *(["--estimator-use-nominal-ring"] if mismatch else []),
                    "--output",
                    output / ("geometry-mismatch" if mismatch else "geometry-sensitivity"),
                ]
                for mismatch in (False, True)
            ],
            *[
                [
                    "dynamic",
                    "--conditions",
                    f"configs/{conditions}.json",
                    "--speech-glob",
                    DATA,
                    "--max-speakers",
                    "8",
                    "--rir-update-ms-override",
                    "25",
                    "--output",
                    output / name,
                ]
                for name, conditions in [
                    ("dynamic", "conditions_dynamic"),
                    ("dynamic-diversity", "conditions_dynamic_diversity"),
                ]
            ],
            [
                "interferer",
                "--config",
                "configs/interferer_pilot.json",
                "--subset-manifest",
                "data/fixtures/librispeech_dev_clean_subset/manifest.json",
                "--output",
                output / "interferer",
            ],
            [
                "room-shape",
                "--data",
                "data/fixtures/librispeech_dev_clean_subset",
                "--output",
                output / "room-shape",
            ],
            *[
                ["paired-static", "--profile", profile, "--output", output / ("paired-" + profile)]
                for profile in ("meeting", "mel")
            ],
            *[
                ["scenes", "--suite", suite, "--output", output / ("scenes-" + suite)]
                for suite in ("meeting", "mel")
            ],
            *[
                [
                    "dynamic",
                    "--conditions",
                    "configs/conditions_dynamic.json",
                    "--speech-glob",
                    DATA,
                    "--max-speakers",
                    "2",
                    "--condition-name",
                    "B1_cart_clean_scripted_motion",
                    "--condition-name",
                    "B2_stationary_Go1_clean_height_proxy",
                    "--rir-update-ms-override",
                    str(interval),
                    "--output",
                    output / f"convergence-{interval}ms",
                ]
                for interval in (100, 50, 25)
            ],
            [
                "temporal",
                *[
                    part
                    for name in (
                        "L_room",
                        "T_room_corner_turn",
                        "trapezoid_orbit_height",
                        "corridor_opposing_motion",
                    )
                    for part in ("--run", output / "scenes-meeting" / ("7mic_" + name))
                ],
                "--method",
                "pra",
                "--output",
                output / "temporal",
            ],
        ]
        for command in commands:
            run_command(command)
    checks = validate_existing(output)
    report = dict(
        status="passed",
        platform=platform.platform(),
        versions={
            name: importlib.metadata.version(name)
            for name in ("numpy", "scipy", "pyroomacoustics", "soundfile")
        },
        python=platform.python_version(),
        checks=checks,
        compared_frame_records=sum(c["compared_records"] for c in checks),
        numerical_tolerance=1e-10,
        timing_comparison=False,
        note="These are correlated frame records from controlled studies, not independent trial counts.",
    )
    target = args.report or output / "comparison_report.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=2) + "\n")
    print(
        f"Passed {len(checks)} comparisons / {report['compared_frame_records']} frame records; report {target}"
    )


if __name__ == "__main__":
    main()
