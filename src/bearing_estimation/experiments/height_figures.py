"""Plot saved height sweeps and compare the zero-height site baseline with real takes."""

import json
from pathlib import Path
import numpy as np
from bearing_estimation.evaluation.height import bearing_metrics, paired_map_difference
from bearing_estimation.io.analysis_layout import NAMES, band_folder
from bearing_estimation.io.files import sha256
from bearing_estimation.io.height_study import load_height_case, load_height_summary
from bearing_estimation.io.integrity import verify_analysis
from bearing_estimation.io.recorded_dataset import contained
from bearing_estimation.io.recordings import load_recorded_bearings
from bearing_estimation.io.tables import write_csv
from bearing_estimation.visualization.height import sensitivity_curves, distance_maps, score_panels


def configure_parser(parser):
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--reference-analysis-run", type=Path)
    parser.add_argument("--output", type=Path, required=True)


def load_case(root, row, manifest):
    case = load_height_case(contained(root / "cases", row["case_id"]))
    identity = json.loads((root / "run.json").read_text())
    for name in ("manifest.json", "frames.csv", "maps.npz"):
        relative = f"cases/{row['case_id']}/{name}"
        if sha256(root / relative) != identity["artifacts_sha256"][relative]:
            raise ValueError(f"height case checksum mismatch: {relative}")
    if (
        case["metadata"]["source_sha256"] != manifest["source_sha256"]
        or not np.array_equal(case["active"], manifest["reference_active"])
        or not np.allclose(case["times"], manifest["frame_centres_s"], atol=1e-10, rtol=0)
    ):
        raise ValueError("height case differs from the common source or frame selection")
    return case


def baseline_comparison(args, manifest, rows):
    previous = args.reference_analysis_run
    verify_analysis(previous)
    prior = json.loads((previous / NAMES["summary"]).read_text())
    if prior["dataset_manifest_sha256"] != manifest["dataset_manifest_sha256"]:
        raise ValueError("baseline comparison requires the same input dataset manifest")
    dataset = json.loads((Path(manifest["dataset_root"]) / "dataset.json").read_text())
    source = next(f for f in dataset["files"] if f["path"] == dataset["stimulus"]["wav"])
    if source["sha256"] != manifest["source_sha256"]:
        raise ValueError("baseline comparison canonical source differs")
    scenes = {s["name"]: s for s in manifest["config"]["scenes"] if "anchor_condition_id" in s}
    comparisons, panels = [], []
    for condition in dataset["conditions"]:
        if condition["obstacle"] is not None or condition["measured_truth_deg"] is None:
            continue
        distance = condition["distance_m"]
        relevant = []
        for row in rows:
            scene = scenes.get(row["scene"])
            if scene is None or float(row["height_offset_m"]) != 0:
                continue
            if (
                float(row["horizontal_distance_m"]) != distance
                or float(row["azimuth_deg"]) != condition["measured_truth_deg"]
            ):
                continue
            pose = next(p["room_pose"] for p in manifest["poses"] if p["pose_id"] == row["pose_id"])
            if not all(
                np.allclose(pose[k], condition[v], rtol=0, atol=1e-9)
                for k, v in (
                    ("array_center_room_m", "array_center_room_m"),
                    ("array_yaw_deg", "array_yaw_deg"),
                    ("source_position_room_m", "source_room_m"),
                )
            ):
                continue
            relevant.append(row)
        if not relevant:
            continue
        saved = load_recorded_bearings(
            previous
            / NAMES["conditions"]
            / condition["id"]
            / band_folder(manifest["config"]["band_hz"])
        )
        analysis = saved["manifest"]["analysis"]
        if (
            analysis["sample_rate_hz"] != manifest["config"]["sample_rate_hz"]
            or analysis["frame_samples"] != manifest["config"]["frame_samples"]
            or analysis["hop_samples"] != manifest["config"]["hop_samples"]
            or saved["manifest"]["geometry"] != manifest["geometry"]
        ):
            raise ValueError("baseline geometry or analysis settings differ")
        indices = np.asarray(manifest["selected_frame_indices"], dtype=int)
        saved_rows = [saved["rows"][i] for i in indices]
        real = dict(
            scores=saved["scores"][indices],
            grid=saved["grid"],
            active=saved["energy_gate"][indices],
            times=np.array([float(r["source_center_s"]) for r in saved_rows]),
        )
        real_metrics = bearing_metrics(saved_rows, condition["measured_truth_deg"])
        selected = {}
        for row in relevant:
            case = load_case(args.run, row, manifest)
            difference = paired_map_difference(case, real)
            comparisons.append(
                dict(
                    condition_id=condition["id"],
                    horizontal_distance_m=distance,
                    model=row["model"],
                    noise_seed=row["noise_seed"],
                    case_id=row["case_id"],
                    compared_active_frames=real_metrics["active_frames"],
                    real_mae_deg=real_metrics["mae_deg"],
                    simulated_mae_deg=float(row["mae_deg"]),
                    real_circular_std_deg=real_metrics["circular_std_deg"],
                    simulated_circular_std_deg=float(row["circular_std_deg"]),
                    **difference,
                    note="Same selected source-active frames; one reported-front real take, pose uncertainty unquantified; zero-height diagnostic only, not height-transfer validation",
                )
            )
            if row["model"] in {"direct_clean", "room_clean"}:
                selected[row["model"]] = case
        if {"direct_clean", "room_clean"} <= selected.keys():
            panels.append(
                [
                    (f"Real | dxy={distance:g} m | dh=0", real),
                    (f"Direct clean | dxy={distance:g} m", selected["direct_clean"]),
                    (f"Assumed room clean | dxy={distance:g} m", selected["room_clean"]),
                ]
            )
    if not comparisons:
        raise ValueError(
            "no exact zero-height site poses available for the real baseline comparison"
        )
    write_csv(args.output / "sim_to_real_baseline.csv", comparisons)
    if panels:
        score_panels(
            panels,
            args.output / "sim_to_real_baseline.png",
            "Same-height baseline | shared waveform, geometry and frame mask | assumed room, not measured transfer functions",
        )
    return dict(
        analysis_run=str(previous),
        analysis_manifest_sha256=sha256(previous / "analysis_manifest.json"),
        compared_cases=len(comparisons),
    )


def run(args):
    manifest, rows = load_height_summary(args.run)
    args.output.mkdir(parents=True, exist_ok=True)
    # Validate an optional comparison before drawing figures or writing derived evidence.
    comparison = baseline_comparison(args, manifest, rows) if args.reference_analysis_run else None
    sensitivity_curves(manifest, rows, args.output)
    distance_maps(manifest, rows, args.output)
    scene = manifest["config"]["scenes"][0]["name"]
    candidates = [r for r in rows if r["scene"] == scene]
    distance = min(float(r["horizontal_distance_m"]) for r in candidates)
    azimuths = sorted({float(r["azimuth_deg"]) for r in candidates})
    angle = 30 if 30 in azimuths else azimuths[0]
    heights = sorted(manifest["config"]["height_offsets_m"])
    heights = list(dict.fromkeys([heights[0], heights[len(heights) // 2], heights[-1]]))
    panels = []
    for model in ("direct_clean", "room_clean"):
        group = []
        for height in heights:
            matches = [
                r
                for r in candidates
                if r["model"] == model
                and float(r["horizontal_distance_m"]) == distance
                and float(r["azimuth_deg"]) == angle
                and float(r["height_offset_m"]) == height
            ]
            if matches:
                group.append(
                    (f"{model} | dh={height:g} m", load_case(args.run, matches[0], manifest))
                )
        if len(group) == len(heights):
            panels.append(group)
    if panels:
        score_panels(
            panels,
            args.output / "height_score_maps.png",
            f"{scene} | dxy={distance:g} m, azimuth={angle:g} deg | fixed source activity; no temporal averaging",
        )
    (args.output / "plot_manifest.json").write_text(
        json.dumps(
            dict(
                numerical_run=str(args.run),
                numerical_manifest_sha256=sha256(args.run / "manifest.json"),
                baseline_comparison=comparison,
                scope=manifest["scope"],
            ),
            indent=2,
        )
        + "\n"
    )
    print("Saved height-study figures:", args.output, flush=True)
