"""Build a local, self-contained real/sim height comparison from verified saved maps."""

import json
from pathlib import Path
from bearing_estimation.io.files import sha256
from bearing_estimation.io.height_comparison import load_comparison
from bearing_estimation.io.tables import write_csv
from bearing_estimation.visualization.height_comparison import write_comparison_html


def configure_parser(parser):
    parser.add_argument("--real-run", type=Path, required=True)
    parser.add_argument("--simulation-run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)


def run(args):
    data = load_comparison(args.real_run, args.simulation_run)
    args.output.mkdir(parents=True, exist_ok=True)
    write_comparison_html(data, args.output / "index.html")
    write_csv(args.output / "paired_comparison.csv", data["comparisons"])
    summaries = [
        dict(
            id=r["id"],
            kind=r["kind"],
            height_m=r["height_m"],
            model=r.get("model"),
            repeat=r.get("repeat"),
            **r["summary"],
        )
        for r in data["series"]
    ]
    write_csv(args.output / "series_summary.csv", summaries)
    manifest = dict(
        kind="height_real_sim_html_comparison",
        schema_version=1,
        real_run=str(args.real_run),
        simulation_run=str(args.simulation_run),
        real_manifest_sha256=sha256(args.real_run / "manifest.json"),
        simulation_manifest_sha256=sha256(args.simulation_run / "manifest.json"),
        paired_active_frames=len(data["times"]),
        series_count=len(data["series"]),
        nominal_azimuth_deg=data["nominal_deg"],
        horizontal_distance_m=data["distance_m"],
        time_policy="Exact shared canonical source frame centres; inactive gaps are not interpolated.",
        score_policy="Raw scores embedded; display normalization is independently per frame to [0,1], not probability or calibrated confidence.",
        geometry_policy="Same nominal room/array/source poses; real per-take exact coordinates and device responses are not known.",
        model_policy=data["sim_manifest"]["scope"],
        publication="Self-contained local HTML, no external scripts, requests or audio upload.",
    )
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(
        f"Saved {len(data['series'])} series / {len(data['times'])} paired frames: {args.output / 'index.html'}"
    )
