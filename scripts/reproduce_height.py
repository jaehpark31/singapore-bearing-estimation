"""Reproduce the retained 2026-11-03 height study from data/ using installed CLI commands."""

import argparse
import json
import math
from pathlib import Path
import subprocess
import sys
import numpy as np
from bearing_estimation.evaluation.compare import compare_csv
from bearing_estimation.io.tables import read_csv


DATASET = Path("data/realworld/kaist-e3-cs-2nd-room0/2026-11-03_uma16-iphone16-height")
REFERENCE = Path(
    "results/realworld/kaist-e3-cs-2nd-room0/2026-11-03_srp-phat_source-height-sensitivity"
)


def compare_height_summary(expected, actual):
    # Height is a numerical key: CSV 0 and 0.0 identify the same condition.
    left = {float(r["planned_height_offset_m"]): r for r in read_csv(expected)}
    right = {float(r["planned_height_offset_m"]): r for r in read_csv(actual)}
    if left.keys() != right.keys():
        raise ValueError("height summary conditions differ")
    fields = [k for k in next(iter(left.values())) if k != "planned_height_offset_m"]
    for height in left:
        for key in fields:
            a, b = float(left[height][key]), float(right[height][key])
            if not math.isfinite(a) or a != b:
                raise ValueError(f"height summary differs: {height}, {key}")
    return dict(
        status="passed",
        compared_records=len(right),
        fields=fields,
        numerical_tolerance=0,
        numerical_height_keys=True,
    )


def validate(reference, output):
    checks = []
    for kind, directory in (("real", "takes"), ("simulation", "cases")):
        expected_ids = {p.name for p in (reference / kind / directory).iterdir() if p.is_dir()}
        actual_ids = {p.name for p in (output / kind / directory).iterdir() if p.is_dir()}
        if expected_ids != actual_ids:
            raise ValueError(f"{kind} case set differs")
        for identifier in sorted(expected_ids):
            expected, actual = (
                reference / kind / directory / identifier,
                output / kind / directory / identifier,
            )
            result = compare_csv(
                expected / "frames.csv",
                actual / "frames.csv",
                keys=["frame_index"],
                fields=[
                    "estimated_deg",
                    "frame_center_s",
                    "source_center_s",
                    "band_rms_dbfs",
                    "source_band_rms_dbfs",
                ],
                atol=0,
            )
            with (
                np.load(expected / "maps.npz", allow_pickle=False) as a,
                np.load(actual / "maps.npz", allow_pickle=False) as b,
            ):
                if set(a.files) != set(b.files) or not all(
                    np.array_equal(a[k], b[k]) for k in a.files
                ):
                    raise ValueError(f"raw map or grid differs: {kind}/{identifier}")
            a, b = read_csv(expected / "frames.csv"), read_csv(actual / "frames.csv")
            if [r["reference_active"] for r in a] != [r["reference_active"] for r in b]:
                raise ValueError("source activity differs")
            checks.append(dict(kind=kind, id=identifier, raw_maps_bitwise_equal=True, **result))
    checks.append(
        dict(
            name="take_summary",
            **compare_csv(
                reference / "real/take_summary.csv",
                output / "real/take_summary.csv",
                keys=["take_id"],
                fields=[
                    "active_circular_mean_deg",
                    "active_circular_std_deg",
                    "delta_mean_direction_deg",
                    "adjacent_jump_over_15deg_count",
                ],
                atol=0,
            ),
        )
    )
    checks.append(
        dict(
            name="height_summary",
            **compare_height_summary(
                reference / "real/height_summary.csv", output / "real/height_summary.csv"
            ),
        )
    )
    report = dict(
        status="passed",
        reference=str(reference),
        output=str(output),
        numerical_tolerance=0,
        compared_frame_records=sum(c["compared_records"] for c in checks if "kind" in c),
        real_take_count=sum(c.get("kind") == "real" for c in checks),
        simulation_case_count=sum(c.get("kind") == "simulation" for c in checks),
        raw_maps_bitwise_equal=True,
        checks=checks,
        input_dataset_manifest_sha256=json.loads((output / "real/manifest.json").read_text())[
            "dataset_manifest_sha256"
        ],
        note="Independent calculation from registered retained inputs. Timing/host paths and renderer styling are excluded from numerical equality; numerical height keys 0 and 0.0 are equivalent.",
    )
    (output / "reproduction_report.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--reference", type=Path, default=REFERENCE)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--compare-only", action="store_true")
    args = parser.parse_args()
    if not args.output.resolve().is_relative_to(Path.cwd().resolve() / "outputs"):
        parser.error("Use a new outputs/<experiment>/<run-id> directory")
    if not args.compare_only:
        if args.output.exists():
            parser.error("Choose a new output directory")
        commands = [
            [
                "analyze-height-recordings",
                "--dataset",
                args.dataset,
                "--output",
                args.output / "real",
            ],
            [
                "height-sensitivity",
                "--dataset",
                args.dataset,
                "--config",
                "configs/height_capture_comparison.json",
                "--output",
                args.output / "simulation",
            ],
            [
                "plot-height-recordings",
                "--run",
                args.output / "real",
                "--output",
                args.output / "figures",
            ],
            [
                "compare-height-recordings",
                "--real-run",
                args.output / "real",
                "--simulation-run",
                args.output / "simulation",
                "--output",
                args.output / "comparison",
            ],
        ]
        for command in commands:
            subprocess.run(
                [sys.executable, "-m", "bearing_estimation", *map(str, command)], check=True
            )
    report = validate(args.reference, args.output)
    print(
        f"Passed {report['compared_frame_records']} frame records / 15 maps: {args.output / 'reproduction_report.json'}"
    )


if __name__ == "__main__":
    main()
