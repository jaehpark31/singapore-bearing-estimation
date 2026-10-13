"""Warmed sequential stage timings on controlled random frames; no accuracy claim."""

from __future__ import annotations

import json
from pathlib import Path
from time import perf_counter_ns
import numpy as np
from bearing_estimation.estimators.mel import MelWeightedSRP
from bearing_estimation.estimators.pra import PraSRP
from bearing_estimation.estimators.srp import SRPPhat
from bearing_estimation.geometry.arrays import uma16_v2_documented, uma8_proxy
from bearing_estimation.io.tables import write_csv


def measure(function, repeats, warm):
    for _ in range(warm):
        function()
    times = []
    for _ in range(repeats):
        begin = perf_counter_ns()
        function()
        times.append((perf_counter_ns() - begin) / 1e6)
    return dict(
        p50_ms=float(np.median(times)),
        p95_ms=float(np.percentile(times, 95)),
        mean_ms=float(np.mean(times)),
        n=repeats,
    )


def run(args):
    if args.repeats < 2 or args.warm < 0:
        raise ValueError("Use at least two repeats and nonnegative warmups")
    rng, rows = np.random.default_rng(args.seed), []
    for geometry in (uma8_proxy(36, seed=17), uma16_v2_documented()):
        frame = rng.normal(size=(geometry.channels, 1920))
        custom = SRPPhat(geometry, 48000, 1920)
        mel = MelWeightedSRP(custom)
        pra = PraSRP(geometry)
        spectrum = np.fft.rfft(frame * pra.window[None, :], axis=1)[:, :, None]
        stages = {
            "custom_total": lambda: custom.estimate(frame),
            "pra_prepared_fft_plus_locate": lambda: pra.estimate(frame),
            "pra_locate_only": lambda: pra.model.locate_sources(spectrum, freq_bins=pra.bins),
            "fft_window_only": lambda: np.fft.rfft(frame * pra.window[None, :], axis=1),
            "mel_hard_total": lambda: mel.estimate(frame, "mel_hard"),
            "mel_soft_total": lambda: mel.estimate(frame, "mel_soft"),
        }
        for name, function in stages.items():
            rows.append(
                dict(
                    geometry=geometry.name,
                    channels=geometry.channels,
                    stage=name,
                    **measure(function, args.repeats, args.warm),
                )
            )
    write_csv(args.output / "stages.csv", rows)
    (args.output / "manifest.json").write_text(
        json.dumps(
            dict(
                seed=args.seed,
                window_ms=40,
                grid_deg=2,
                repeats=args.repeats,
                warmups=args.warm,
                scope="Warmed sequential estimator stages; random computation input. No RIR/input/VAD/USB/ROS.",
                note="Host-specific timings; run without concurrent jobs. Not device end-to-end latency.",
                archived_private_modevector_diagnostic="Historical evidence; not a public API dependency",
            ),
            indent=2,
        )
        + "\n"
    )
    print("Measured", len(rows), "estimator stages")


def configure_parser(parser):
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=100)
    parser.add_argument("--warm", type=int, default=10)
    parser.add_argument("--seed", type=int, default=420)
    return parser
