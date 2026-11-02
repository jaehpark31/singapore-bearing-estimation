"""Sweep source height using the unchanged iPhone playback waveform and PRA estimator."""

import json
import os
from pathlib import Path
import numpy as np
from bearing_estimation.acoustics.measured import render_measured_room
from bearing_estimation.evaluation.dataset_recording import align_source, estimate_dataset_band
from bearing_estimation.evaluation.height import (
    source_activity,
    noisy_aligned_audio,
    bearing_metrics,
    add_height_deltas,
)
from bearing_estimation.geometry.height import height_poses
from bearing_estimation.io.files import sha256
from bearing_estimation.io.height_study import read_height_config, validate_height_config
from bearing_estimation.io.recorded_dataset import contained, verify_recorded_dataset
from bearing_estimation.io.recordings import read_recording, read_channel_geometry
from bearing_estimation.io.tables import write_csv

DATASET = "data/realworld/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16"


def configure_parser(parser):
    parser.add_argument("--dataset", type=Path, default=Path(DATASET))
    parser.add_argument("--config", type=Path, default=Path("configs/height_sensitivity.json"))
    parser.add_argument("--scenes", nargs="+")
    parser.add_argument("--models", nargs="+")
    parser.add_argument("--heights-m", type=float, nargs="+")
    parser.add_argument("--distances-m", type=float, nargs="+")
    parser.add_argument("--azimuths-deg", type=float, nargs="+")
    parser.add_argument("--noise-seeds", type=int, nargs="+")
    parser.add_argument("--grid-deg", type=float)
    parser.add_argument(
        "--active-frames", type=int, help="Common active frames; use 0 for all source-active frames"
    )
    parser.add_argument("--output", type=Path, required=True)


def selected_config(args):
    config = read_height_config(args.config)
    for key in ("scenes", "models"):
        selected = getattr(args, key)
        if selected is not None:
            if set(selected) - {r["name"] for r in config[key]}:
                raise ValueError(f"unknown {key}: {selected}")
            config[key] = [r for r in config[key] if r["name"] in selected]
    for option, key in (
        ("heights_m", "height_offsets_m"),
        ("noise_seeds", "noise_seeds"),
        ("grid_deg", "grid_deg"),
        ("active_frames", "active_frames_per_case"),
    ):
        value = getattr(args, option)
        if value is not None:
            config[key] = value
    for scene in config["scenes"]:
        for option, key in (
            ("distances_m", "horizontal_distances_m"),
            ("azimuths_deg", "azimuths_deg"),
        ):
            value = getattr(args, option)
            if value is not None:
                scene[key] = value
    validate_height_config(config)
    return config


def check_scene_anchors(config, dataset):
    conditions = {c["id"]: c for c in dataset["conditions"]}
    for scene in config["scenes"]:
        if "anchor_condition_id" not in scene:
            continue
        anchor = conditions[scene["anchor_condition_id"]]
        if (
            anchor["obstacle"] is not None
            or not np.allclose(scene["room_m"], dataset["room_dimensions_m"])
            or not np.allclose(scene["array_center_m"], anchor["array_center_room_m"])
            or scene["array_yaw_deg"] != anchor["array_yaw_deg"]
        ):
            raise ValueError("site scene must retain its recorded room and array pose")


def run(args):
    config = selected_config(args)
    verification = verify_recorded_dataset(args.dataset)
    dataset = json.loads((args.dataset / "dataset.json").read_text())
    check_scene_anchors(config, dataset)
    source_path = contained(args.dataset, dataset["stimulus"]["wav"])
    source, rate = read_recording(source_path)
    if source.shape[1] != 1 or rate != config["sample_rate_hz"]:
        raise ValueError("unchanged 48 kHz canonical mono playback is required")
    source = source[:, 0]
    geometry_path = contained(args.dataset, dataset["geometry"])
    geometry, columns, geometry_metadata = read_channel_geometry(geometry_path, 16)
    if columns.tolist() != list(range(16)):
        raise ValueError("height study requires confirmed original 16-channel USB geometry")
    poses = height_poses(config, geometry)  # Validate ALL coordinates before computation.
    interval = dataset["stimulus"]["content_interval_s"]
    source_starts, active, sample_mask = source_activity(
        source, rate, interval, config["frame_samples"], config["hop_samples"]
    )
    available = np.flatnonzero(active)
    count = config["active_frames_per_case"]
    if count > len(available):
        raise ValueError("requested more active frames than the canonical source provides")
    chosen = (
        available
        if count == 0
        else available[np.rint(np.linspace(0, len(available) - 1, count)).astype(int)]
    )
    manifest = dict(
        kind="source_height_sensitivity",
        schema_version=1,
        dataset_root=str(args.dataset),
        dataset_id=dataset["dataset_id"],
        dataset_manifest_sha256=sha256(args.dataset / "dataset.json"),
        source_wav=str(source_path),
        source_sha256=sha256(source_path),
        source_policy="Canonical PCM unchanged, full padding and content retained; no normalization, cropping, tiling or resampling",
        source_content_interval_s=interval,
        source_samples=len(source),
        geometry=geometry_metadata,
        geometry_sha256=sha256(geometry_path),
        verification=verification,
        config=config,
        frame_centres_s=((source_starts[chosen] + config["frame_samples"] / 2) / rate).tolist(),
        reference_active=active[chosen].tolist(),
        selected_frame_indices=chosen.tolist(),
        all_source_frame_centres_s=((source_starts + config["frame_samples"] / 2) / rate).tolist(),
        all_source_reference_active=active.tolist(),
        selection_policy="Evenly spaced indices among canonical source-active frames; selected once before rendering, independent of estimated angles. 0 requests all active frames. Sparse-frame percentiles are descriptive",
        alignment_policy="Broadband 10 ms envelope alignment of CLEAN rendering, held fixed for all its noise seeds; source activity is scoring-only",
        snr_policy="Broadband mean received power over all channels and union of source-active windows; white noise only within aligned content; same noise samples on source clock per seed; not ambient/SPL model",
        aggregation="One fixed stimulus. Noise seeds are synthetic repeats; overlapping frames are descriptive, not independent trials or speaker replication",
        thread_environment={
            k: os.environ.get(k)
            for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")
        },
        scope="Ideal omnidirectional source/mics, fixed horizontal array, deterministic shoebox RIRs. Assumed absorption, not measured RT60. No phone/board response, scattering or diffraction. A site-pose baseline match cannot validate height transfer to real recordings",
        poses=poses,
    )
    args.output.mkdir(parents=True, exist_ok=True)
    summaries = []
    for pose in poses:
        rendered = {}
        room_pose = pose["room_pose"]
        for model in config["models"]:
            key = (model["absorption"], model["max_order"])
            if key not in rendered:
                clean, acoustic_pose = render_measured_room(
                    geometry,
                    source,
                    rate,
                    room_pose["room_dimensions_m"],
                    room_pose["array_center_room_m"],
                    room_pose["array_yaw_deg"],
                    room_pose["source_position_room_m"],
                    *key,
                )
                alignment, _ = align_source(clean, source, rate, interval)
                if not alignment["passes_heuristic"]:
                    raise ValueError(f"clean source alignment needs review: {pose['pose_id']}")
                rendered[key] = (clean, acoustic_pose, alignment)
            clean, acoustic_pose, alignment = rendered[key]
            seeds = [None] if model["snr_db"] is None else config["noise_seeds"]
            for seed in seeds:
                audio, actual_snr = noisy_aligned_audio(
                    clean, alignment, sample_mask, rate, model["snr_db"], seed
                )
                rows, scores, grid = estimate_dataset_band(
                    audio,
                    source,
                    rate,
                    geometry,
                    alignment,
                    config["band_hz"],
                    grid_deg=config["grid_deg"],
                    frame_indices=chosen,
                )
                if not np.array_equal([r["reference_active"] for r in rows], active[chosen]):
                    raise ValueError("source activity changed across height conditions")
                case_id = (
                    f"{pose['pose_id']}_{model['name']}_{seed if seed is not None else 'clean'}"
                )
                folder = args.output / "cases" / case_id
                folder.mkdir(parents=True)
                write_csv(folder / "frames.csv", rows)
                np.savez_compressed(folder / "maps.npz", scores=scores, grid_deg=grid)
                summary = dict(
                    case_id=case_id,
                    **{k: v for k, v in pose.items() if k != "room_pose"},
                    model=model["name"],
                    noise_seed=seed,
                    snr_db=model["snr_db"],
                    measured_snr_db=actual_snr,
                    alignment_pearson=alignment["pearson"],
                    **bearing_metrics(rows, pose["azimuth_deg"]),
                )
                metadata = dict(
                    summary=summary.copy(),
                    acoustic_pose=acoustic_pose,
                    alignment=alignment,
                    model=model,
                    source_sha256=manifest["source_sha256"],
                )
                (folder / "manifest.json").write_text(json.dumps(metadata, indent=2) + "\n")
                summaries.append(summary)
        print(
            f"Completed {pose['pose_id']}: {pose['scene']}, dxy={pose['horizontal_distance_m']:g} m, az={pose['azimuth_deg']:g} deg, dh={pose['height_offset_m']:g} m",
            flush=True,
        )
    add_height_deltas(summaries)
    write_csv(args.output / "summary.csv", summaries)
    manifest["case_count"] = len(summaries)
    manifest["frame_count"] = sum(r["frames"] for r in summaries)
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Saved {len(summaries)} cases / {manifest['frame_count']} frame records", flush=True)
