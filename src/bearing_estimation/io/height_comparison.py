"""Validate saved real/sim height studies and pair complete active source frames."""

import json
from pathlib import Path
import numpy as np
from bearing_estimation.evaluation.height import paired_map_difference
from bearing_estimation.evaluation.height_comparison import series_summary
from bearing_estimation.io.files import sha256
from bearing_estimation.io.height_study import load_height_case, load_height_summary


def verify_run(root):
    root = Path(root).resolve()
    record = json.loads((root / "run.json").read_text())
    for name, digest in record["artifacts_sha256"].items():
        file = (root / name).resolve()
        if not file.is_relative_to(root) or sha256(file) != digest:
            raise ValueError(f"saved run checksum mismatch: {name}")


def pair_active_frames(real, simulated):
    """Require the complete identical active timeline, angle grid and map peaks."""
    selected = {}
    for name, case in (("real", real), ("simulation", simulated)):
        mask = case["active"]
        if not mask.any():
            raise ValueError("comparison requires source-active frames")
        selected[name] = {
            **case,
            "scores": case["scores"][mask],
            "times": case["times"][mask],
            "active": np.ones(int(mask.sum()), dtype=bool),
            "rows": [row for row, flag in zip(case["rows"], mask) if flag],
        }
    a, b = selected["real"], selected["simulation"]
    if not np.array_equal(a["grid"], b["grid"]) or not np.array_equal(a["times"], b["times"]):
        raise ValueError("real/sim require identical complete active source times and angle grids")
    return a, b


def load_comparison(real_root, simulation_root):
    real_root, simulation_root = Path(real_root), Path(simulation_root)
    verify_run(real_root)
    verify_run(simulation_root)
    real_manifest = json.loads((real_root / "manifest.json").read_text())
    plan = json.loads((real_root / "capture_plan_snapshot.json").read_text())
    sim_manifest, sim_rows = load_height_summary(simulation_root)
    if real_manifest["kind"] != "height_realworld_first_comparison":
        raise ValueError("real input must be a saved height capture comparison")
    for key in ("source_sha256", "geometry_sha256"):
        if real_manifest[key] != sim_manifest[key] or plan[key] != real_manifest[key]:
            raise ValueError(f"real/sim input identity differs: {key}")
    real_settings, sim_settings = real_manifest["settings"], sim_manifest["config"]
    if (
        real_settings["method"] != "pra"
        or real_settings["temporal_smoothing"]
        or any(
            real_settings[k] != sim_settings[k]
            for k in ("frame_samples", "hop_samples", "grid_deg", "band_hz")
        )
        or sim_settings["sample_rate_hz"] != 48000
    ):
        raise ValueError("real/sim estimator settings differ")
    if sim_settings["active_frames_per_case"] != 0:
        raise ValueError("simulation must use all source-active frames (--active-frames 0)")
    if real_manifest["source_content_interval_s"] != sim_manifest["source_content_interval_s"]:
        raise ValueError("real/sim source content windows differ")
    scenes = sim_settings["scenes"]
    if len(scenes) != 1:
        raise ValueError("select one simulation scene matching the capture plan")
    scene = scenes[0]
    for sim_key, plan_key in (
        ("room_m", "planned_room_dimensions_m"),
        ("array_center_m", "planned_array_center_room_m"),
        ("array_yaw_deg", "planned_array_yaw_deg"),
    ):
        if not np.allclose(scene[sim_key], plan[plan_key], rtol=0, atol=1e-9):
            raise ValueError(f"simulation differs from nominal capture geometry: {sim_key}")
    height = plan["measured_array_plane_height_m"]
    if height is None or not np.isclose(scene["array_center_m"][2], height):
        raise ValueError("simulation array height differs from reported measurement")
    hop_s = real_settings["hop_samples"] / sim_settings["sample_rate_hz"]
    takes = plan["takes"]
    heights = sorted({t["height_offset_m"] for t in takes})
    repeats = sorted({t["repeat"] for t in takes})
    if 0 not in heights:
        raise ValueError("zero-height baseline required")
    if len(takes) != len(heights) * len(repeats) or len(
        {(t["height_offset_m"], t["repeat"]) for t in takes}
    ) != len(takes):
        raise ValueError("each height must have one take per repeat")
    nominal = takes[0]["nominal_azimuth_deg"]
    distance = takes[0]["horizontal_distance_m"]
    if any(
        t["nominal_azimuth_deg"] != nominal or t["horizontal_distance_m"] != distance for t in takes
    ):
        raise ValueError("comparison needs fixed horizontal distance and nominal azimuth")
    if scene["horizontal_distances_m"] != [distance] or scene["azimuths_deg"] != [nominal]:
        raise ValueError("simulation horizontal geometry differs from capture plan")
    series, comparisons = [], []
    common_times, common_grid = None, None
    for h in heights:
        simulated = {}
        for model in ("direct_clean", "room_clean"):
            matches = [
                r for r in sim_rows if float(r["height_offset_m"]) == h and r["model"] == model
            ]
            if len(matches) != 1:
                raise ValueError(f"expected one {model} case at height {h}")
            row = matches[0]
            case = load_height_case(simulation_root / "cases" / row["case_id"])
            if (
                case["metadata"]["acoustic_pose"]["speed_of_sound_m_s"]
                != real_manifest["speed_of_sound_m_s"]
            ):
                raise ValueError("real/sim speed of sound differs")
            if not np.all(case["active"]):
                raise ValueError("simulation comparison must contain only all active frames")
            simulated[model] = case
        for take in [t for t in takes if t["height_offset_m"] == h]:
            real = load_height_case(real_root / "takes" / take["take_id"])
            for model, case in simulated.items():
                paired_real, paired_sim = pair_active_frames(real, case)
                comparisons.append(
                    dict(
                        take_id=take["take_id"],
                        height_offset_m=h,
                        repeat=take["repeat"],
                        model=model,
                        compared_active_frames=len(paired_real["times"]),
                        **paired_map_difference(paired_sim, paired_real),
                    )
                )
            if common_times is None:
                common_times, common_grid = paired_real["times"], paired_real["grid"]
            if not np.array_equal(common_times, paired_real["times"]) or not np.array_equal(
                common_grid, paired_real["grid"]
            ):
                raise ValueError("capture takes do not share identical source times/grid")
            series.append(
                dict(
                    id=take["take_id"],
                    kind="real",
                    height_m=h,
                    repeat=take["repeat"],
                    summary=series_summary(paired_real, nominal, hop_s),
                    case=paired_real,
                )
            )
        for model, case in simulated.items():
            series.append(
                dict(
                    id=f"{model}_h{h:g}",
                    kind="simulation",
                    height_m=h,
                    model=model,
                    summary=series_summary(case, nominal, hop_s),
                    case=case,
                )
            )
    baselines = {
        (r["kind"], r.get("model"), r.get("repeat")): r["summary"]["mean_deg"]
        for r in series
        if r["height_m"] == 0
    }
    for item in series:
        baseline = baselines[(item["kind"], item.get("model"), item.get("repeat"))]
        item["summary"]["delta_mean_deg"] = (
            item["summary"]["mean_deg"] - baseline + 180
        ) % 360 - 180
    if len(common_times) != real_manifest["active_frames_per_take"]:
        raise ValueError("active frame count differs from real manifest")
    return dict(
        series=series,
        comparisons=comparisons,
        times=common_times,
        grid=common_grid,
        heights=heights,
        repeats=repeats,
        nominal_deg=nominal,
        distance_m=distance,
        hop_s=hop_s,
        real_manifest=real_manifest,
        sim_manifest=sim_manifest,
        plan=plan,
    )
