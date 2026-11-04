"""Draw saved height capture summaries and full source-aligned bearing tracks."""

import json
from pathlib import Path
from bearing_estimation.io.files import sha256
from bearing_estimation.io.height_comparison import verify_run
from bearing_estimation.io.height_study import load_height_case
from bearing_estimation.io.tables import read_csv
from bearing_estimation.visualization.height_capture import plot_capture


def configure_parser(parser):
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)


def run(args):
    verify_run(args.run)
    manifest = json.loads((args.run / "manifest.json").read_text())
    if manifest["kind"] != "height_realworld_first_comparison":
        raise ValueError("a saved height capture run is required")
    plan = json.loads((args.run / "capture_plan_snapshot.json").read_text())
    summaries = read_csv(args.run / "take_summary.csv")
    data = {}
    for row in summaries:
        case = load_height_case(args.run / "takes" / row["take_id"])
        if int(case["active"].sum()) != manifest["active_frames_per_take"]:
            raise ValueError("source activity differs from manifest")
        import numpy as np

        data[row["take_id"]] = (
            case["times"],
            np.array([float(r["estimated_deg"]) for r in case["rows"]]),
            case["active"],
        )
    args.output.mkdir(parents=True, exist_ok=True)
    plot_capture(summaries, data, plan, args.output)
    (args.output / "manifest.json").write_text(
        json.dumps(
            dict(
                kind="height_capture_first_comparison_figures",
                numerical_run=str(args.run),
                numerical_manifest_sha256=sha256(args.run / "manifest.json"),
                numerical_run_record_sha256=sha256(args.run / "run.json"),
                policy="Saved evidence only; no estimator calls, smoothing or frame re-selection.",
            ),
            indent=2,
        )
        + "\n"
    )
    print(f"Saved height capture figures: {args.output}")
