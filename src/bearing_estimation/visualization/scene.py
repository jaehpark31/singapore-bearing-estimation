"""Room and trajectory panels drawn exclusively from saved run evidence."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from matplotlib.patches import Polygon

from bearing_estimation.geometry.motion import microphone_world_positions
from bearing_estimation.geometry.arrays import Geometry
from bearing_estimation.io.results import load_series
from .style import COLORS, LABELS, break_wrap, configure_style, normalized_maps, plt, shade_inactive


def coordinate(row, role):
    names = ("array", "robot") if role == "receiver" else ("source",)
    for name in names:
        if name + "_x_m" in row:
            return np.array([float(row[name + "_" + axis + "_m"]) for axis in "xyz"])
    raise ValueError("Room view needs saved source and receiver positions")


def scene_context(view):
    metadata = view["metadata"]
    if isinstance(metadata.get("scene"), dict):
        scene = metadata["scene"]
        geometry = metadata["geometry"]
    else:
        condition = view["selection"].get("condition")
        from bearing_estimation.io.tables import read_csv

        table = read_csv(view["directory"] / "condition_table.csv")
        spec = next(row for row in table if row["condition"] == condition)
        x, y, z = json.loads(spec["room_m"])
        scene = dict(name=condition, outline=[[0, 0], [x, 0], [x, y], [0, y]], height=z)
        geometry = next(
            g for g in metadata["geometries"] if g["name"] == view["selection"]["geometry"]
        )
    ray_file = view["directory"] / "rays.json"
    rays = json.loads(ray_file.read_text()) if ray_file.exists() else {}
    return (
        scene,
        Geometry(
            geometry["name"],
            np.array(geometry["xyz_m"]),
            geometry["evidence"],
            geometry.get("description", "Saved simulated array coordinates"),
        ),
        rays,
    )


def render(view, index, context):
    scene, geometry, stored_rays = context
    row = view["rows"][index]
    center, source = coordinate(row, "receiver"), coordinate(row, "source")
    yaw = float(row.get("yaw_deg", row.get("robot_yaw_deg", 0)))
    microphones = microphone_world_positions(geometry, center, yaw)
    outline = np.array(scene["outline"], dtype=float)
    outline = np.vstack([outline, outline[0]])
    figure = plt.figure(figsize=(12, 7), layout="constrained")
    grids = figure.add_gridspec(2, 2)
    room_ax = figure.add_subplot(grids[0, 0], projection="3d")
    top = figure.add_subplot(grids[0, 1])
    score_ax = figure.add_subplot(grids[1, 0])
    track_ax = figure.add_subplot(grids[1, 1])
    for height in (0, scene["height"]):
        room_ax.plot(outline[:, 0], outline[:, 1], height, color="#8195A0", lw=1)
    for point in outline[:-1]:
        room_ax.plot([point[0]] * 2, [point[1]] * 2, [0, scene["height"]], color="#8195A0", lw=0.7)
    room_ax.scatter(*source, s=45, color="#DE794B", label="Speech source")
    room_ax.scatter(
        microphones[:, 0],
        microphones[:, 1],
        microphones[:, 2],
        s=12,
        color="#087F8C",
        label="Microphones",
    )
    rays = stored_rays.get(str(row["frame_index"]), [{"label": "direct", "hit_m": None}])
    for ray in rays:
        points = np.stack(
            [center, source] if ray["hit_m"] is None else [center, ray["hit_m"], source]
        )
        room_ax.plot(
            points[:, 0],
            points[:, 1],
            points[:, 2],
            ls="-" if ray["hit_m"] is None else "--",
            lw=1.2,
            label=ray["label"],
        )
    maximum = outline.max(axis=0)
    room_ax.set(
        xlim=(0, maximum[0]),
        ylim=(0, maximum[1]),
        zlim=(0, scene["height"]),
        xlabel="x (m)",
        ylabel="y (m)",
        zlabel="z (m)",
        title="Saved room geometry and paths",
    )
    room_ax.set_box_aspect((maximum[0], maximum[1], scene["height"]))
    room_ax.view_init(elev=25, azim=-60)
    room_ax.legend(fontsize=7, ncol=2, loc="upper left")
    centers = np.stack([coordinate(r, "receiver") for r in view["rows"]])
    sources = np.stack([coordinate(r, "source") for r in view["rows"]])
    top.add_patch(Polygon(outline, facecolor="#EAF1F4", edgecolor="#8195A0"))
    top.plot(sources[:, 0], sources[:, 1], ls="--", color="#DE794B", label="Speech path")
    top.plot(centers[:, 0], centers[:, 1], ls=":", color="#173149", label="Receiver path")
    top.scatter(*center[:2], color="#087F8C", s=45)
    top.scatter(*source[:2], color="#DE794B", s=45)
    for bearing, color, style, label in [
        (view["truth"][index], "black", "-", "True"),
        (view["prediction"][index], COLORS.get(view["method"], "#087F8C"), "--", "Estimate"),
    ]:
        angle = np.deg2rad(bearing + yaw)
        top.plot(
            [center[0], center[0] + np.cos(angle)],
            [center[1], center[1] + np.sin(angle)],
            color=color,
            ls=style,
            lw=2,
            label=f"{label} {bearing:.0f}° local",
        )
    top.set(xlabel="x (m)", ylabel="y (m)", title=f"Top view | yaw {yaw:.1f}°")
    top.set_aspect("equal")
    top.legend(fontsize=7)
    if view["scores"] is not None:
        score = normalized_maps(view["scores"][[index]])[0]
        score_ax.plot(view["grid"], score, color=COLORS.get(view["method"], "#087F8C"))
        score_ax.axvline(view["truth"][index], color="black", label="True")
        score_ax.axvline(view["prediction"][index], ls="--", color="#087F8C", label="Peak")
        score_ax.set(
            xlim=(0, 360), ylim=(0, 1.05), xlabel="Local azimuth (°)", ylabel="Normalized SRP score"
        )
        score_ax.legend(fontsize=8)
    else:
        score_ax.axis("off")
        score_ax.text(
            0.1,
            0.5,
            "No SRP map stored in this historical run.\nTrack values remain available.",
            transform=score_ax.transAxes,
        )
    score_ax.set_title("Actual saved analysis-frame map")
    track_ax.plot(view["time"], break_wrap(view["truth"]), color="black", label="True")
    track_ax.plot(
        view["time"],
        break_wrap(view["prediction"]),
        color=COLORS.get(view["method"], "#087F8C"),
        label="Estimate",
    )
    track_ax.axvline(view["time"][index], color="#DE794B")
    shade_inactive(track_ax, view["time"], view["active"])
    track_ax.set(xlabel="Frame-centre time (s)", ylabel="Local azimuth (°)", ylim=(0, 360))
    track_ax.legend(fontsize=8)
    state = "active" if view["active"][index] else "inactive / unscored"
    evidence = "assumed ring proxy" if "assumed" in geometry.evidence else "documented coordinates"
    figure.suptitle(
        f"{scene['name']} | {LABELS.get(view['method'], view['method'])}\n"
        f"t={view['time'][index]:.2f}s | {state} | {geometry.channels}-mic {evidence}",
        fontsize=13,
        weight="bold",
    )
    return figure


def run(args):
    configure_style()
    view = load_series(
        args.run,
        args.method,
        {"condition": args.condition, "geometry": args.geometry, "speaker_id": args.speaker},
    )
    context = scene_context(view)
    args.output.mkdir(parents=True, exist_ok=True)
    index = args.frame if args.frame is not None else len(view["time"]) // 2
    if not 0 <= index < len(view["time"]):
        raise ValueError("--frame is outside the selected series")
    figure = render(view, index, context)
    figure.savefig(args.output / "scene.png", dpi=180)
    figure.savefig(args.output / "scene.pdf")
    plt.close(figure)
    if args.animate:
        from .export import export_animation

        export_animation(view, context, args.output, args.fps, args.video)
    print("Saved room view to", args.output)


def configure_parser(parser):
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--method")
    parser.add_argument("--condition")
    parser.add_argument("--geometry")
    parser.add_argument("--speaker")
    parser.add_argument("--frame", type=int)
    parser.add_argument("--animate", action="store_true")
    parser.add_argument("--fps", type=int, default=10)
    parser.add_argument(
        "--video", action="store_true", help="Also write MP4; requires ffmpeg or the video extra"
    )
    return parser
