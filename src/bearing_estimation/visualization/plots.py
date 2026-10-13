"""Result-only tables, frame diagnostics and time maps; no simulation imports."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from bearing_estimation.io.files import sha256
from bearing_estimation.io.results import load_series
from bearing_estimation.io.tables import read_csv, write_csv
from .style import (
    COLORS,
    LABELS,
    break_wrap,
    cell_edges,
    configure_style,
    normalized_maps,
    plt,
    shade_inactive,
)


def time_map(view):
    if view["scores"] is None:
        raise ValueError(
            "This run has no saved SRP map; use --kind track or generate a map-enabled run"
        )
    figure, axes = plt.subplots(
        2,
        1,
        figsize=(12, 7),
        sharex=True,
        gridspec_kw={"height_ratios": [3, 1]},
        layout="constrained",
    )
    ax, error = axes
    image = ax.pcolormesh(
        cell_edges(view["time"]),
        cell_edges(view["grid"]),
        normalized_maps(view["scores"]).T,
        cmap="magma",
        vmin=0,
        vmax=1,
        shading="flat",
        rasterized=True,
    )
    ax.plot(view["time"], break_wrap(view["truth"]), color="#44DFE5", lw=2, label="True bearing")
    ax.plot(
        view["time"],
        break_wrap(view["prediction"]),
        color="white",
        ls="--",
        lw=1.2,
        label="Saved map peak",
    )
    shade_inactive(ax, view["time"], view["active"])
    ax.set(ylabel="Local azimuth (°)", ylim=(0, 360), yticks=np.arange(0, 361, 45))
    ax.legend(loc="upper right", facecolor="#173149", labelcolor="white")
    figure.colorbar(image, ax=ax, label="Per-frame normalized SRP score")
    error.plot(view["time"], np.where(view["active"], view["error"], np.nan), color="#DE794B")
    shade_inactive(error, view["time"], view["active"])
    error.set(xlabel="Analysis-frame centre time (s)", ylabel="Active error (°)", ylim=(0, 180))
    error.grid(alpha=0.15)
    figure.suptitle(
        "SRP azimuth × time | "
        + LABELS.get(view["method"], view["method"])
        + "\n"
        + " | ".join(
            str(view["selection"].get(k, ""))
            for k in ("condition", "scene", "geometry")
            if view["selection"].get(k)
        ),
        weight="bold",
        fontsize=11,
    )
    return figure


def track(view):
    figure, axes = plt.subplots(2, 1, figsize=(11, 6), sharex=True, layout="constrained")
    ax, error = axes
    ax.plot(view["time"], break_wrap(view["truth"]), color="black", label="True")
    ax.plot(
        view["time"],
        break_wrap(view["prediction"]),
        color=COLORS.get(view["method"], "#087F8C"),
        label=LABELS.get(view["method"], view["method"]),
    )
    ax.set(ylabel="Local azimuth (°)", ylim=(0, 360))
    ax.legend()
    error.plot(view["time"], np.where(view["active"], view["error"], np.nan), color="#DE794B")
    error.set(xlabel="Analysis-frame centre time (s)", ylabel="Active error (°)", ylim=(0, 180))
    for axis in axes:
        shade_inactive(axis, view["time"], view["active"])
        axis.grid(alpha=0.15)
    figure.suptitle("Bearing track | " + str(view["selection"]), fontsize=10)
    return figure


def summary(directory):
    rows = read_csv(directory / "frames.csv")
    groups = {}
    for row in rows:
        field = "error_deg" if "error_deg" in row else "mixed_target_error_deg"
        if row.get(field, "") != "":
            key = (row.get("geometry", "array"), row.get("method", "baseline"))
            speaker = row.get("speaker_id", row.get("target_speaker_id", "utterance"))
            groups.setdefault(key, {}).setdefault(speaker, []).append(float(row[field]))
    report = []
    for (geometry, method), speakers in sorted(groups.items()):
        means = [np.mean(errors) for errors in speakers.values()]
        report.append(
            dict(
                geometry=geometry,
                method=method,
                speakers=len(speakers),
                mean_speaker_mae_deg=float(np.mean(means)),
            )
        )
    if not report:
        raise ValueError("No scored errors in this run")
    figure, ax = plt.subplots(figsize=(12, max(4, 0.55 * len(report))), layout="constrained")
    labels = [r["geometry"] + " | " + LABELS.get(r["method"], r["method"]) for r in report]
    ax.barh(
        labels,
        [r["mean_speaker_mae_deg"] for r in report],
        color=[COLORS.get(r["method"], "#173149") for r in report],
    )
    ax.set(xlabel="Mean speaker MAE (°)", title="Selected run: descriptive error summary")
    ax.grid(axis="x", alpha=0.15)
    return figure, report


def frame_diagnostic(directory):
    with np.load(directory / "example_frame.npz", allow_pickle=False) as data:
        figure, axes = plt.subplots(2, 1, figsize=(11, 7), layout="constrained")
        methods = [m for m in COLORS if m + "_scores" in data]
        for method in methods:
            score = data[method + "_scores"]
            norm = normalized_maps(score[None, :])[0]
            axes[0].plot(data["grid_deg"], norm, label=LABELS[method], color=COLORS[method])
            if method != "pra":
                axes[1].plot(
                    data["frequencies_hz"],
                    data[method + "_weights"],
                    label=LABELS[method],
                    color=COLORS[method],
                )
        axes[0].axvline(float(data["truth_deg"]), ls="--", color="black", label="True")
        axes[0].set(xlabel="Local azimuth (°)", ylabel="Per-map normalized score", xlim=(0, 360))
        axes[1].set(xlabel="Original FFT-bin frequency (Hz)", ylabel="Post-PHAT weight")
        weighted = [data[m + "_weights"] for m in methods if m != "pra"]
        if weighted:
            used = np.any(np.asarray(weighted) != 0, axis=0)
            if used.any():
                upper = min(data["frequencies_hz"][-1], data["frequencies_hz"][used][-1] * 1.125)
                axes[1].set_xlim(0, upper)
        for ax in axes:
            ax.legend()
            ax.grid(alpha=0.15)
        figure.suptitle("First saved input frame | observed-audio frequency weighting")
    return figure


def condition_comparison(directory, method):
    rows = read_csv(directory / "condition_summary.csv")
    available = {r["method"] for r in rows}
    method = method or ("mel_soft" if "mel_soft" in available else "pra")
    if "baseline" not in available or method not in available:
        raise ValueError("Condition comparison needs baseline and the selected method")
    geometries = sorted({r["geometry"] for r in rows})
    conditions = list(dict.fromkeys((r["room"], r["pose"]) for r in rows))
    snrs = sorted({float(r["snr_db"]) for r in rows})
    matrices, records = [], []
    for geometry in geometries:
        matrix = np.full((len(conditions), len(snrs)), np.nan)
        for i, (room, pose) in enumerate(conditions):
            for j, snr in enumerate(snrs):
                selected = {
                    r["method"]: float(r["speaker_mean_mae_deg"])
                    for r in rows
                    if r["geometry"] == geometry
                    and r["room"] == room
                    and r["pose"] == pose
                    and float(r["snr_db"]) == snr
                }
                if "baseline" in selected and method in selected:
                    matrix[i, j] = selected["baseline"] - selected[method]
                    records.append(
                        dict(
                            geometry=geometry,
                            room=room,
                            pose=pose,
                            snr_db=snr,
                            method=method,
                            mae_improvement_deg=float(matrix[i, j]),
                        )
                    )
        matrices.append(matrix)
    scale = max(0.1, max(float(np.nanmax(np.abs(m))) for m in matrices))
    figure, axes = plt.subplots(
        1, len(geometries), figsize=(6 * len(geometries), 5), squeeze=False, layout="constrained"
    )
    for ax, geometry, matrix in zip(axes[0], geometries, matrices):
        image = ax.imshow(matrix, cmap="PiYG", vmin=-scale, vmax=scale, aspect="auto")
        ax.set_xticks(range(len(snrs)), [f"{snr:g} dB" for snr in snrs])
        ax.set_yticks(range(len(conditions)), [f"{room} / {pose}" for room, pose in conditions])
        ax.set_title(
            "UMA-16 documented grid" if "uma16" in geometry else "7-mic assumed ring proxy"
        )
        for i in range(matrix.shape[0]):
            for j in range(matrix.shape[1]):
                if np.isfinite(matrix[i, j]):
                    ax.text(
                        j,
                        i,
                        f"{matrix[i, j]:+.1f}°",
                        ha="center",
                        va="center",
                        color="white" if abs(matrix[i, j]) > 0.65 * scale else "#173149",
                    )
    figure.colorbar(image, ax=axes[0].tolist(), label="Baseline MAE − comparison MAE (°)")
    figure.suptitle(
        LABELS.get(method, method) + " | paired condition comparison\n"
        "Positive = lower observed error; equal speaker weight within each condition",
        fontsize=12,
    )
    return figure, records


def latency_chart(directory):
    rows = read_csv(directory / "stages.csv")
    figure, ax = plt.subplots(figsize=(11, 7), layout="constrained")
    labels = [f"{r['channels']} mic | {r['stage']}" for r in rows]
    median = np.array([float(r["p50_ms"]) for r in rows])
    p95 = np.array([float(r["p95_ms"]) for r in rows])
    ax.barh(labels, median, color="#087F8C", label="Median")
    ax.scatter(p95, np.arange(len(rows)), color="#DE794B", label="p95")
    ax.set(xlabel="Estimator stage time (ms)", title="Warmed process | compute-only stage timings")
    ax.grid(axis="x", alpha=0.15)
    ax.legend()
    return figure


def run(args):
    configure_style()
    args.output.mkdir(parents=True, exist_ok=True)
    selection = {}
    if args.kind == "summary":
        figure, rows = summary(args.run)
        write_csv(args.output / "summary.csv", rows)
    elif args.kind == "frame":
        figure = frame_diagnostic(args.run)
    elif args.kind == "conditions":
        figure, rows = condition_comparison(args.run, args.method)
        write_csv(args.output / "condition_comparison.csv", rows)
    elif args.kind == "latency":
        figure = latency_chart(args.run)
    else:
        view = load_series(
            args.run,
            args.method,
            {"condition": args.condition, "geometry": args.geometry, "speaker_id": args.speaker},
        )
        selection = view["selection"]
        figure = time_map(view) if args.kind == "time-map" else track(view)
    for extension in ("png", "pdf"):
        figure.savefig(args.output / (args.kind + "." + extension), dpi=args.dpi)
    plt.close(figure)
    manifest = dict(
        kind=args.kind,
        source_frames_sha256=sha256(
            args.run / ("stages.csv" if args.kind == "latency" else "frames.csv")
        ),
        selection=selection,
        normalization="per frame/map, not calibrated confidence",
        note="Grey is oracle-inactive; angular wrap is broken; frame means are descriptive",
    )
    (args.output / "visualization.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print("Saved", args.kind, "PNG/PDF to", args.output)


def configure_parser(parser):
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--kind",
        choices=["summary", "track", "time-map", "frame", "conditions", "latency"],
        default="summary",
    )
    parser.add_argument("--method")
    parser.add_argument("--condition")
    parser.add_argument("--geometry")
    parser.add_argument("--speaker")
    parser.add_argument("--dpi", type=int, default=200)
    return parser
