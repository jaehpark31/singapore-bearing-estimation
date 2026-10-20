"""Replay saved recorded bearings in a self-contained local 3D scene and timeline."""

import base64
import hashlib
from importlib.resources import files
import json
from pathlib import Path
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from bearing_estimation.io.files import sha256
from bearing_estimation.io.recordings import load_recorded_bearings
from bearing_estimation.visualization.style import break_wrap, configure_style


def configure_parser(parser):
    parser.add_argument("--runs", type=Path, nargs="+", required=True)
    parser.add_argument("--output", type=Path, required=True)


def replay_payload(series):
    manifest = series["manifest"]
    preview = series["directory"] / "preview_mono.wav"
    return dict(
        label=manifest["label"],
        method=manifest["analysis"]["method"],
        placement=manifest["scene"]["placement_description"],
        distance_m=manifest["scene"]["approximate_distance_m"],
        source_xyz=manifest["scene"]["source_position_local_m"],
        microphones=manifest["geometry"]["xyz_m"],
        usb_channels=manifest["geometry"]["usb_channels_one_based"],
        geometry_status=manifest["geometry"]["evidence_status"],
        start_s=manifest["analysis"]["interval_s"][0],
        duration_s=manifest["preview"]["duration_s"],
        gate_db=manifest["analysis"]["energy_gate_db"],
        times_s=np.round(series["time_s"] - manifest["analysis"]["interval_s"][0], 6).tolist(),
        angles_deg=series["estimated_deg"].tolist(),
        gate=series["energy_gate"].tolist(),
        power_db=np.round(series["band_power_contrast_db"], 3).tolist(),
        audio="data:audio/wav;base64," + base64.b64encode(preview.read_bytes()).decode("ascii"),
        analysis=manifest["analysis"],
        summary=manifest["summary"],
    )


def plot_tracks(series_list, output):
    configure_style()
    # Preserve user labels when a CJK font is installed; stay portable otherwise.
    cjk_font = None
    for name in (
        "Noto Sans CJK KR",
        "AppleGothic",
        "NanumGothic",
        "Malgun Gothic",
        "Noto Sans CJK JP",
    ):
        try:
            font_manager.findfont(name, fallback_to_default=False)
            cjk_font = name
            break
        except ValueError:
            continue
    fig, axes = plt.subplots(
        2,
        len(series_list),
        figsize=(7 * len(series_list), 7),
        squeeze=False,
        constrained_layout=True,
    )
    for column, series in enumerate(series_list):
        manifest = series["manifest"]
        times, angles, gate = series["time_s"], series["estimated_deg"], series["energy_gate"]
        axes[0, column].plot(times, break_wrap(angles), color="#b3b3b3", linewidth=0.6)
        axes[0, column].scatter(
            times[gate], angles[gate], s=9, color="#775EAF", label="PRA; energy gate passed"
        )
        label = manifest["label"]
        if not label.isascii() and cjk_font is None:
            label = f"Recording {column + 1}: {Path(manifest['source_recording']).parent.name}"
        axes[0, column].set(
            ylim=(-5, 365),
            yticks=[0, 90, 180, 270, 360],
            ylabel="Horizontal azimuth (deg)",
            title=label,
        )
        if cjk_font:
            axes[0, column].title.set_fontfamily(cjk_font)
        axes[0, column].legend(loc="upper right", fontsize=8)
        scores = series["scores"]
        span = np.ptp(scores, axis=1, keepdims=True)
        normalized = (scores - scores.min(axis=1, keepdims=True)) / np.maximum(span, 1e-12)
        image = np.ma.masked_where(np.broadcast_to(~gate[:, None], scores.shape), normalized)
        axes[1, column].pcolormesh(
            times, series["grid"], image.T, shading="nearest", cmap="viridis", vmin=0, vmax=1
        )
        axes[1, column].set(
            xlabel="Recording frame-centre time (s)",
            ylabel="Candidate azimuth (deg)",
            title="SRP map / frame range; energy-gated display",
        )
    fig.suptitle(
        "PRA SRP-PHAT | Qualitative function checks | Unverified channel geometry | No measured bearing truth"
    )
    fig.savefig(output, dpi=160)
    plt.close(fig)


def run(args):
    series = [load_recorded_bearings(directory) for directory in args.runs]
    args.output.mkdir(parents=True, exist_ok=True)
    template = (
        files("bearing_estimation.visualization").joinpath("hardware_replay.html").read_text()
    )
    data = json.dumps([replay_payload(item) for item in series], ensure_ascii=False).replace(
        "<", "\\u003c"
    )
    (args.output / "replay.html").write_text(
        template.replace("__RUN_DATA_JSON__", data), encoding="utf-8"
    )
    plot_tracks(series, args.output / "bearing_tracks.png")
    manifest = dict(
        kind="recorded_bearing_replay",
        schema_version=1,
        template_sha256=hashlib.sha256(template.encode()).hexdigest(),
        source_runs=[
            dict(
                path=str(directory),
                manifest_sha256=sha256(directory / "manifest.json"),
                frames_sha256=sha256(directory / "frames.csv"),
                maps_sha256=sha256(directory / "maps.npz"),
                preview_sha256=sha256(directory / "preview_mono.wav"),
            )
            for directory in args.runs
        ],
        scope="Saved-frame qualitative replay only; horizontal bearing with unverified geometry. Phone positions are schematic, no measured bearing truth. Excluded from quantitative calibration and accuracy evaluation. Embedded preview is normalized mono. No external network resources.",
    )
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print("Saved local 3D replay:", args.output / "replay.html")
