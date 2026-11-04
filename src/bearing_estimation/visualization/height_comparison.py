"""Serialize saved real/sim maps into a portable, offline HTML comparison."""

from importlib.resources import files
import json
import numpy as np


def comparison_payload(data):
    series = []
    for item in data["series"]:
        case = item["case"]
        entry = {k: v for k, v in item.items() if k != "case"}
        entry["angles"] = [float(row["estimated_deg"]) for row in case["rows"]]
        # Keep raw score doubles, including exact saved peak ordering.
        entry["scores"] = case["scores"].tolist()
        series.append(entry)
    scene = data["sim_manifest"]["config"]["scenes"][0]
    return dict(
        schemaVersion=1,
        heights=data["heights"],
        repeats=data["repeats"],
        times=data["times"].tolist(),
        grid=data["grid"].tolist(),
        hop=data["hop_s"],
        nominal=data["nominal_deg"],
        distance=data["distance_m"],
        sourceInterval=data["real_manifest"]["source_content_interval_s"],
        fullTimes=data["sim_manifest"]["all_source_frame_centres_s"],
        sourceSha256=data["real_manifest"]["source_sha256"],
        geometrySha256=data["real_manifest"]["geometry_sha256"],
        room=scene["room_m"],
        arrayCenter=scene["array_center_m"],
        yaw=scene["array_yaw_deg"],
        models=data["sim_manifest"]["config"]["models"],
        series=series,
        comparisons=data["comparisons"],
        measuredHeight=data["plan"]["measured_array_plane_height_m"],
        activeFrames=int(np.asarray(data["times"]).size),
    )


def write_comparison_html(data, output):
    payload = json.dumps(
        comparison_payload(data), ensure_ascii=False, allow_nan=False, separators=(",", ":")
    )
    payload = (
        payload.replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    )
    template = (
        files("bearing_estimation.visualization").joinpath("height_comparison.html").read_text()
    )
    output.write_text(template.replace("__COMPARISON_DATA__", payload), encoding="utf-8")
