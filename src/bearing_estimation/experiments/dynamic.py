"""Small reproducible continuous-speech pilot for two moving Task 2.3 scenes.

This is a quasi-static, emission-time, overlap-add RIR approximation. It is
useful for checking an algorithm under scripted motion; it is not a measured
model of a cart or Go1 body, and it does not include Doppler or USB timing.
"""

from __future__ import annotations
import argparse
import json
import platform
from pathlib import Path
from time import perf_counter
import numpy as np
import pyroomacoustics as pra
import scipy
import soundfile
from bearing_estimation import __version__
from bearing_estimation.audio.waveforms import add_noise, load_mono
from bearing_estimation.geometry.arrays import uma16_v2_documented, uma8_proxy
from bearing_estimation.estimators.srp import SRPPhat
from bearing_estimation.evaluation.metrics import circular_error_deg
from bearing_estimation.geometry.motion import pose_at, local_truth
from bearing_estimation.acoustics.moving import rir_at, snapshot_knots, render_weighted_rirs
from bearing_estimation.evaluation.activity import oracle_activity
from bearing_estimation.evaluation.sampling import select_frame_indices
from bearing_estimation.io.files import sha256, speaker_id, select_speech
from bearing_estimation.io.dynamic_config import validate_conditions
from bearing_estimation.io.tables import write_csv as _write_csv
from bearing_estimation.evaluation.aggregation import _summary


def run(args: argparse.Namespace) -> None:
    run_started = perf_counter()
    conditions = validate_conditions(args.conditions)
    if args.condition_name:
        selected = set(args.condition_name)
        conditions = [condition for condition in conditions if condition["name"] in selected]
        if len(conditions) != len(selected):
            raise ValueError("--condition-name contains an unknown or duplicate condition")
    if args.rir_update_ms_override is not None:
        if not 20 <= args.rir_update_ms_override <= 500:
            raise ValueError("--rir-update-ms-override must be 20..500")
        conditions = [
            {**condition, "rir_update_ms": args.rir_update_ms_override} for condition in conditions
        ]
    files = select_speech(args.speech_glob, args.max_speakers)
    geos = [
        uma16_v2_documented(),
        uma8_proxy(
            args.uma8_radius_mm, args.uma8_rotation_deg, args.uma8_angular_jitter_deg, args.seed
        ),
    ]
    frame_samples = round(args.sample_rate_hz * args.window_ms / 1000)
    hop_samples = round(args.sample_rate_hz * args.hop_ms / 1000)
    if frame_samples < 8 or hop_samples < 1 or args.window_ms > 100:
        raise ValueError("invalid analysis window or hop")
    estimators = {
        geo.name: SRPPhat(geo, args.sample_rate_hz, frame_samples, args.grid_deg) for geo in geos
    }
    args.output.mkdir(parents=True, exist_ok=True)
    frames: list[dict] = []
    saved_maps: list[np.ndarray] = []
    condition_table: list[dict] = []
    rir_cache: dict[str, tuple[np.ndarray, list[dict], float]] = {}
    for condition_index, condition in enumerate(conditions):
        dry_samples = round(float(condition["duration_s"]) * args.sample_rate_hz)
        if dry_samples < frame_samples:
            raise ValueError(f"{condition['name']}: duration shorter than analysis window")
        acoustic_key = json.dumps(
            {
                key: value
                for (key, value) in condition.items()
                if key not in {"name", "scenario", "noise_type", "snr_db"}
            },
            sort_keys=True,
        )
        reused_rir = acoustic_key in rir_cache
        if not reused_rir:
            knots = snapshot_knots(
                dry_samples, args.sample_rate_hz, float(condition["rir_update_ms"])
            )
            t0 = perf_counter()
            snapshots = [
                rir_at(condition, geos, args.sample_rate_hz, int(knot) / args.sample_rate_hz)
                for knot in knots
            ]
            rir_ms = (perf_counter() - t0) * 1000
            rir_cache[acoustic_key] = (knots, snapshots, rir_ms)
        (knots, snapshots, rir_ms) = rir_cache[acoustic_key]
        condition_table.append(
            {
                "condition": condition["name"],
                "scenario": condition["scenario"],
                "room_m": json.dumps(condition["room_m"]),
                "absorption": condition["absorption"],
                "max_order": condition["max_order"],
                "duration_s": condition["duration_s"],
                "rir_update_ms": condition["rir_update_ms"],
                "rir_snapshots": len(knots),
                "robot_start_m": json.dumps(condition["robot_start_m"]),
                "robot_end_m": json.dumps(condition["robot_end_m"]),
                "yaw_start_deg": condition["yaw_start_deg"],
                "yaw_end_deg": condition["yaw_end_deg"],
                "source_start_m": json.dumps(condition["source_start_m"]),
                "source_end_m": json.dumps(condition["source_end_m"]),
                "noise_type": condition["noise_type"],
                "snr_db": condition["snr_db"],
                "rir_cache_reused": reused_rir,
                "rir_compute_ms_offline": rir_ms,
            }
        )
        for file_index, path in enumerate(files):
            source = load_mono(path, args.sample_rate_hz)
            dry = np.zeros(dry_samples, dtype=np.float64)
            used = min(len(source), dry_samples)
            dry[:used] = source[:used]
            rendered = render_weighted_rirs(dry, knots, snapshots, geos)
            starts = np.arange(0, dry_samples - frame_samples + 1, hop_samples, dtype=int)
            active = oracle_activity(dry, starts, frame_samples, condition, args.sample_rate_hz)
            active_mask = np.zeros(dry_samples, dtype=bool)
            for start in starts[active]:
                active_mask[start : start + frame_samples] = True
            if not np.any(active_mask):
                raise ValueError(f"{path.name}: no oracle-active windows")
            case_seed = args.seed + file_index * 100003 + condition_index * 1009
            audio = {
                geo.name: add_noise(
                    rendered[geo.name][:, :dry_samples],
                    condition["noise_type"],
                    condition["snr_db"],
                    case_seed,
                    args.sample_rate_hz,
                    active_mask,
                )
                for geo in geos
            }
            for frame_index in select_frame_indices(len(starts), args.max_frames_per_scene):
                start = int(starts[frame_index])
                center_s = (int(start) + frame_samples / 2) / args.sample_rate_hz
                (truth, world_truth, distance, receiver, source_xyz) = local_truth(
                    condition, center_s
                )
                offset = source_xyz - receiver
                elevation = float(np.rad2deg(np.arctan2(offset[2], np.hypot(offset[0], offset[1]))))
                (_, yaw, _) = pose_at(condition, center_s)
                for geo in geos:
                    frame = audio[geo.name][:, start : start + frame_samples]
                    clean_frame = rendered[geo.name][:, start : start + frame_samples]
                    noise_frame = frame - clean_frame
                    signal_power = float(np.mean(clean_frame**2))
                    noise_power = float(np.mean(noise_frame**2))
                    local_snr = (
                        10 * np.log10(max(signal_power, 1e-20) / noise_power)
                        if noise_power > 1e-20
                        else ""
                    )
                    t0 = perf_counter()
                    estimate, confidence, scores = estimators[geo.name].estimate_with_scores(frame)
                    estimate_ms = (perf_counter() - t0) * 1000
                    saved_maps.append(scores)
                    frames.append(
                        {
                            "scene_id": f"c{condition_index:02d}_f{file_index:02d}",
                            "condition": condition["name"],
                            "scenario": condition["scenario"],
                            "speech_file": str(path),
                            "speaker_id": speaker_id(path),
                            "case_seed": case_seed,
                            "geometry": geo.name,
                            "geometry_evidence": geo.evidence,
                            "frame_index": frame_index,
                            "frame_center_s": center_s,
                            "robot_x_m": float(receiver[0]),
                            "robot_y_m": float(receiver[1]),
                            "robot_z_m": float(receiver[2]),
                            "robot_yaw_deg": yaw,
                            "source_x_m": float(source_xyz[0]),
                            "source_y_m": float(source_xyz[1]),
                            "source_z_m": float(source_xyz[2]),
                            "distance_m": distance,
                            "gt_elevation_deg": elevation,
                            "gt_world_azimuth_deg": world_truth,
                            "gt_robot_local_azimuth_deg": truth,
                            "estimated_local_azimuth_deg": estimate,
                            "oracle_speech_active": bool(active[frame_index]),
                            "error_deg": circular_error_deg(estimate, truth)
                            if active[frame_index]
                            else "",
                            "confidence": confidence,
                            "estimate_ms": estimate_ms,
                            "local_snr_db": local_snr,
                            "noise_type": condition["noise_type"],
                            "snr_db": condition["snr_db"],
                            "rir_snapshots": len(knots),
                        }
                    )
            print(
                f"{condition['name']} / speaker {speaker_id(path)}: {len(starts)} frames, {len(knots)} RIR snapshots"
            )
    _write_csv(args.output / "condition_table.csv", condition_table)
    _write_csv(args.output / "frames.csv", frames)
    np.savez_compressed(
        args.output / "maps.npz",
        scores=np.asarray(saved_maps),
        grid_deg=estimators[geos[0].name].grid,
    )
    _write_csv(args.output / "scene_summary.csv", _summary(frames))
    run_wall_s = perf_counter() - run_started
    manifest = {
        "experiment_version": __version__,
        "experiment_kind": "scripted dynamic pilot",
        "dynamic_module_sha256": sha256(Path(__file__)),
        "conditions_file": str(args.conditions.resolve()),
        "conditions_sha256": sha256(args.conditions),
        "selected_condition_names": [condition["name"] for condition in conditions],
        "rir_update_ms_override": args.rir_update_ms_override,
        "speech_files_sha256": {str(path): sha256(path) for path in files},
        "speech_native_info": {
            str(path): {
                "sample_rate_hz": soundfile.info(path).samplerate,
                "channels": soundfile.info(path).channels,
                "duration_s": soundfile.info(path).duration,
                "excerpt_start_s": 0.0,
            }
            for path in files
        },
        "source_label": args.source_label,
        "speaker_selection": "one filename per distinct speaker ID",
        "seed": args.seed,
        "sample_rate_hz": args.sample_rate_hz,
        "window_ms": args.window_ms,
        "hop_ms": args.hop_ms,
        "grid_deg": args.grid_deg,
        "max_frames_per_scene": args.max_frames_per_scene,
        "frame_selection": "all frames unless capped; capped frames are evenly spaced from first to last across the complete scene",
        "run_wall_s": run_wall_s,
        "unique_rir_trajectories": len(rir_cache),
        "rir_snapshots_by_condition": {
            row["condition"]: row["rir_snapshots"] for row in condition_table
        },
        "rir_update_ms_by_condition": {
            row["condition"]: row["rir_update_ms"] for row in condition_table
        },
        "geometries": [
            {
                "name": geo.name,
                "evidence": geo.evidence,
                "description": geo.description,
                "xyz_m": geo.xyz_m.tolist(),
            }
            for geo in geos
        ],
        "versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "soundfile": soundfile.__version__,
            "pyroomacoustics": pra.__version__,
        },
        "motion_model": "linear world xyz and yaw interpolation; 3D room/RIR knots; yaw-only horizontal array orientation",
        "render_model": "one continuous dry utterance; triangular partition-of-unity at source time, sum h_k * (w_k dry) via overlap-add",
        "source_preprocessing": "downmix if needed, rational polyphase resample to requested sample rate, zero-mean and peak normalization, first duration_s without repetition; zero-pad only if shorter",
        "ground_truth": "line-of-sight world azimuth minus array yaw at analysis frame centre; direct propagation-time correction not applied",
        "elevation_scope": "GT elevation is recorded and can be high for the 0.60 m B2 mount proxy; estimator searches horizontal azimuth only",
        "oracle_activity": "dry-source frame energy after approximate direct travel delay; not a deployed VAD",
        "snr_reference": "per-array active rendered-speech power / added independent-channel perturbation power",
        "timing_scope": "estimate_ms is SRP estimator only; RIR generation and overlap-add are offline simulation cost",
        "limitations": [
            "UMA-8 v2 seven-microphone coordinates and RAW USB channel map are unverified; the seven-ring is a proxy.",
            "Quasi-static image-source RIR snapshots approximate motion; Doppler, within-knot motion and moving-receiver retarded-time acoustics are omitted.",
            "Shoebox walls use uniform absorption; no measured RT60, irregular walls, scattering, occlusion or body diffraction.",
            "No cart rolling/motor recording and no Go1 idle/body/structure-borne noise or body shadowing are represented.",
            "B2 uses an assumed 0.60 m Go1 microphone mounting height; the actual mount height and pose are unverified.",
            "Independent-channel noise is synthetic sensor stress only, not a spatial robot noise source.",
            "Frames within a scene overlap and are correlated; scene_summary.csv percentiles are descriptive, not population confidence intervals.",
            "No USB capture, pose-sensor clock synchronization, ROS, or end-to-end latency measurement.",
        ],
    }
    (args.output / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(
        f"Wrote {len(frames)} frame rows and {len(_summary(frames))} per-scene rows to {args.output}"
    )


def configure_parser(parser):
    parser.add_argument("--conditions", type=Path, required=True)
    parser.add_argument("--speech-glob", action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-label", default="user_supplied_continuous_speech")
    parser.add_argument("--seed", type=int, default=23)
    parser.add_argument("--max-speakers", type=int, default=2)
    parser.add_argument(
        "--condition-name", action="append", help="restrict to named condition; repeatable"
    )
    parser.add_argument(
        "--rir-update-ms-override",
        type=float,
        help="replace every selected condition's RIR knot interval for convergence checks",
    )
    parser.add_argument("--max-frames-per-scene", type=int)
    parser.add_argument("--sample-rate-hz", type=int, default=48000)
    parser.add_argument("--window-ms", type=float, default=40)
    parser.add_argument("--hop-ms", type=float, default=20)
    parser.add_argument("--grid-deg", type=float, default=2)
    parser.add_argument("--uma8-radius-mm", type=float, default=36)
    parser.add_argument("--uma8-rotation-deg", type=float, default=0)
    parser.add_argument("--uma8-angular-jitter-deg", type=float, default=0)
    return parser
