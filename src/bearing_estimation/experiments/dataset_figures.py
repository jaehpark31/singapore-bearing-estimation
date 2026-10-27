"""Redraw dataset figures from saved evidence without recomputing estimates."""

import json
from pathlib import Path
from bearing_estimation.io.files import sha256
from bearing_estimation.io.analysis_layout import NAMES as F
from bearing_estimation.visualization.dataset_analysis import plot_dataset


def configure_parser(parser):
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--analysis-run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)


def run(args):
    dataset = json.loads((args.dataset / "dataset.json").read_text())
    summary = json.loads((args.analysis_run / F["summary"]).read_text())
    if sha256(args.dataset / "dataset.json") != summary["dataset_manifest_sha256"]:
        raise ValueError("dataset changed since analysis; cannot relabel saved results")
    conditions = [c for c in dataset["conditions"] if c["id"] in summary["condition_ids"]]
    plot_dataset(args.analysis_run, conditions, dataset, args.output)
    (args.output / "manifest.json").write_text(
        json.dumps(
            dict(
                kind="saved_dataset_figures",
                dataset_id=dataset["dataset_id"],
                source_run=str(args.analysis_run),
                source_summary_sha256=sha256(args.analysis_run / F["summary"]),
                note="Redraw only; saved frames, maps and metrics unchanged",
            ),
            indent=2,
        )
        + "\n"
    )
    print("Saved dataset figures:", args.output)
