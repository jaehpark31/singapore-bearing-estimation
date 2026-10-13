"""Training-free causal means: inactive history is included, future/oracle masks excluded."""

from __future__ import annotations

import json
from pathlib import Path
import numpy as np
from bearing_estimation.io.results import load_series
from bearing_estimation.io.tables import write_csv
from .maps import normalized_maps


def run(args):
    summaries, frames = [], []
    for directory in args.run:
        view = load_series(directory, args.method)
        if view["scores"] is None:
            raise ValueError("Temporal analysis needs a saved SRP map")
        times = view["time"]
        differences = np.diff(times)
        if not len(differences) or not np.allclose(differences, differences[0]):
            raise ValueError("Use regularly sampled full-scene maps for temporal analysis")
        scaled = normalized_maps(view["scores"])
        scene = view["metadata"].get("scene", directory.name)
        name = scene["name"] if isinstance(scene, dict) else scene
        for width in args.history_maps:
            if width < 1:
                raise ValueError("History widths must be positive")
            average = np.array(
                [scaled[max(0, i - width + 1) : i + 1].mean(axis=0) for i in range(len(times))]
            )
            pred = view["grid"][np.argmax(average, axis=1)]
            errors = np.abs((pred - view["truth"] + 180) % 360 - 180)
            summaries.append(
                dict(
                    scene=name,
                    model="raw map maximum" if width == 1 else f"causal {width}-map mean",
                    history_ms=float(differences[0] * 1000 * (width - 1)),
                    n_active=int(view["active"].sum()),
                    active_mae_deg=float(errors[view["active"]].mean()),
                    active_p90_deg=float(np.percentile(errors[view["active"]], 90)),
                    inactive_frames_in_history="included, no VAD",
                )
            )
            for index in range(len(times)):
                frames.append(
                    dict(
                        scene=name,
                        frame_index=index,
                        time_s=float(times[index]),
                        active=bool(view["active"][index]),
                        history_maps=width,
                        truth_deg=float(view["truth"][index]),
                        estimate_deg=float(pred[index]),
                        error_deg=float(errors[index]) if view["active"][index] else "",
                    )
                )
    write_csv(args.output / "frames.csv", frames)
    write_csv(args.output / "summary.csv", summaries)
    (args.output / "manifest.json").write_text(
        json.dumps(
            dict(
                method="Causal arithmetic mean of per-frame normalized maps",
                history_maps=args.history_maps,
                learned_model=False,
                oracle_role="Activity used for scoring only; all history maps enter the mean",
            ),
            indent=2,
        )
        + "\n"
    )
    print("Wrote", len(summaries), "temporal comparisons")


def configure_parser(parser):
    parser.add_argument("--run", type=Path, action="append", required=True)
    parser.add_argument("--method")
    parser.add_argument("--history-maps", type=int, nargs="+", default=[1, 5, 15])
    parser.add_argument("--output", type=Path, required=True)
    return parser
