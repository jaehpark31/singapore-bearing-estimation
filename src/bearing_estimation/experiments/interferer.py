"""Reproducible static two-speaker, spatially coherent interference pilot."""

from __future__ import annotations
import json
import platform
from collections import defaultdict
from pathlib import Path
import numpy as np
import pyroomacoustics as pra
import scipy
import soundfile as sf
from bearing_estimation.audio.waveforms import load_mono
from bearing_estimation.geometry.arrays import uma16_v2_documented, uma8_proxy
from bearing_estimation.acoustics.shoebox import (
    build_shared_shoebox_rirs,
    convolve_shared_rirs,
    source_direction,
)
from bearing_estimation.estimators.srp import SRPPhat
from bearing_estimation.evaluation.metrics import circular_error_deg
from bearing_estimation.io.files import sha256 as _sha256
from bearing_estimation.io.tables import write_csv as _write_csv


def _source_xyz(room: dict, role: str) -> list[float]:
    dims = np.asarray(room["room_m"], dtype=float)
    center = np.array([dims[0] / 2, dims[1] / 2, room["array_height_m"]])
    pose = room[role]
    source = center + pose["distance_m"] * source_direction(
        pose["azimuth_deg"], pose["elevation_deg"]
    )
    if np.any(source <= 0.05) or np.any(source >= dims - 0.05):
        raise ValueError(f"{room['name']} {role} outside room interior")
    return source.tolist()


def _config(path: Path) -> dict:
    config = json.loads(path.read_text(encoding="utf-8"))
    if len(config["rooms"]) < 2 or len(config["tir_db"]) < 2:
        raise ValueError("pilot requires at least two rooms and two TIRs")
    if len(config["pairs"]) < 2:
        raise ValueError("pilot requires at least two distinct-speaker pairs")
    if len({room["name"] for room in config["rooms"]}) != len(config["rooms"]):
        raise ValueError("room names must be unique")
    if len(config["tir_db"]) != len(set(config["tir_db"])):
        raise ValueError("TIR values must be unique")
    for room in config["rooms"]:
        if (
            circular_error_deg(room["target"]["azimuth_deg"], room["interferer"]["azimuth_deg"])
            < 20
        ):
            raise ValueError("target and interferer must have distinct azimuths")
        _source_xyz(room, "target")
        _source_xyz(room, "interferer")
    if config["speech_seconds"] <= config["window_ms"] / 1000:
        raise ValueError("speech duration must exceed frame length")
    return config


def _source_files(path: Path, pairs: list[dict]) -> dict[str, dict]:
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if not manifest.get("archive_md5_verified") or not manifest.get("decode_validation", {}).get(
        "all_files_decoded"
    ):
        raise ValueError("input subset lacks full archive or decode verification")
    rows = {row["utterance_id"]: row for row in manifest["utterances"]}
    needed = {pair[role] for pair in pairs for role in ("target", "interferer")}
    if not needed <= rows.keys():
        raise ValueError(f"unknown utterance IDs: {sorted(needed - rows.keys())}")
    for pair in pairs:
        if rows[pair["target"]]["speaker_id"] == rows[pair["interferer"]]["speaker_id"]:
            raise ValueError(f"same-speaker pair: {pair}")
    base = path.parent.parent
    for utterance_id in needed:
        row = rows[utterance_id]
        audio_path = (base / row["path"]).resolve()
        if not audio_path.is_file() or _sha256(audio_path) != row["sha256"]:
            raise ValueError(f"missing or hash-mismatched FLAC: {utterance_id}")
        row["absolute_path"] = audio_path
    return rows


def _speech_excerpt(
    path: Path, samples: int, rate: int, rng: np.random.Generator
) -> tuple[np.ndarray, int]:
    speech = load_mono(path, rate)
    if len(speech) < samples:
        raise ValueError(f"speech shorter than requested excerpt: {path}")
    offset = int(rng.integers(0, len(speech) - samples + 1))
    return (speech[offset : offset + samples].copy(), offset)


def _oracle_active(
    source: np.ndarray, rate: int, frame: int, hop: int, direct_distance_m: float
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    starts = np.arange(0, len(source) - frame + 1, hop, dtype=int)
    direct_delay = round(direct_distance_m / 343 * rate)
    energy = np.asarray(
        [
            np.mean(
                source[max(0, start - direct_delay) : max(0, start - direct_delay) + frame] ** 2
            )
            for start in starts
        ]
    )
    active = np.flatnonzero(energy >= max(float(energy.max()) * 0.01, 1e-08))
    if len(active) == 0:
        raise ValueError("no oracle-active speech windows")
    active_mask = np.zeros(len(source), dtype=bool)
    for start in starts[active]:
        active_mask[start : start + frame] = True
    return (starts, active, active_mask)


def _rir_fields(geometries: list, room: dict, rate: int) -> tuple[dict, dict]:
    result = {}
    timing = {}
    for role in ("target", "interferer"):
        pose = room[role]
        (result[role], timing[role]) = build_shared_shoebox_rirs(
            geometries,
            tuple(room["room_m"]),
            float(room["absorption"]),
            int(room["max_order"]),
            float(pose["azimuth_deg"]),
            float(pose["elevation_deg"]),
            float(pose["distance_m"]),
            float(room["array_height_m"]),
            rate,
        )
    return (result, timing)


def run_pilot(config_path: Path, subset_manifest_path: Path, output: Path) -> None:
    config = _config(config_path)
    source_rows = _source_files(subset_manifest_path, config["pairs"])
    output.mkdir(parents=True, exist_ok=True)
    rate = int(config["sample_rate_hz"])
    frame = round(rate * config["window_ms"] / 1000)
    hop = round(rate * config["hop_ms"] / 1000)
    total = round(rate * config["speech_seconds"])
    if frame < 8 or hop < 1 or total <= frame:
        raise ValueError("invalid sample rate, frame, hop or duration")
    geometries = [
        uma16_v2_documented(),
        uma8_proxy(
            float(config["uma8_proxy_radius_mm"]),
            float(config["uma8_proxy_rotation_deg"]),
            float(config["uma8_proxy_angular_jitter_deg"]),
            int(config["seed"]),
        ),
    ]
    reference = geometries[0].name
    estimators = {
        geo.name: SRPPhat(geo, rate, frame, float(config["grid_deg"])) for geo in geometries
    }
    fields = {room["name"]: _rir_fields(geometries, room, rate) for room in config["rooms"]}
    frame_rows: list[dict] = []
    scene_rows: list[dict] = []
    pair_metadata: list[dict] = []
    for pair_index, pair in enumerate(config["pairs"]):
        target_meta = source_rows[pair["target"]]
        interferer_meta = source_rows[pair["interferer"]]
        pair_seed = int(config["seed"]) + pair_index * 1009
        rng = np.random.default_rng(pair_seed)
        (target, target_offset) = _speech_excerpt(target_meta["absolute_path"], total, rate, rng)
        (interferer, interferer_offset) = _speech_excerpt(
            interferer_meta["absolute_path"], total, rate, rng
        )
        pair_metadata.append(
            {
                "pair_id": pair["id"],
                "pair_seed": pair_seed,
                "target_id": pair["target"],
                "target_speaker_id": target_meta["speaker_id"],
                "target_sha256": target_meta["sha256"],
                "target_source_offset_samples": target_offset,
                "interferer_id": pair["interferer"],
                "interferer_speaker_id": interferer_meta["speaker_id"],
                "interferer_sha256": interferer_meta["sha256"],
                "interferer_source_offset_samples": interferer_offset,
            }
        )
        for room in config["rooms"]:
            (room_fields, _) = fields[room["name"]]
            target_rendered = convolve_shared_rirs(geometries, target, room_fields["target"])
            interferer_rendered = convolve_shared_rirs(
                geometries, interferer, room_fields["interferer"]
            )
            (starts, target_active, active_mask) = _oracle_active(
                target, rate, frame, hop, float(room["target"]["distance_m"])
            )
            (_, interferer_active, _) = _oracle_active(
                interferer, rate, frame, hop, float(room["interferer"]["distance_m"])
            )
            overlapping = np.intersect1d(target_active, interferer_active, assume_unique=True)
            if len(overlapping) == 0:
                raise ValueError(f"no overlapping speech: {pair['id']} {room['name']}")
            max_frames = int(config["max_frames_per_scene"])
            if len(overlapping) > max_frames:
                selected = overlapping[
                    np.rint(np.linspace(0, len(overlapping) - 1, max_frames)).astype(int)
                ]
            else:
                selected = overlapping
            ref_target_power = float(np.mean(target_rendered[reference][:, active_mask] ** 2))
            ref_interferer_power = float(
                np.mean(interferer_rendered[reference][:, active_mask] ** 2)
            )
            if min(ref_target_power, ref_interferer_power) <= 1e-16:
                raise ValueError(f"zero target or interferer power: {pair['id']} {room['name']}")
            for tir_index, requested_tir in enumerate(config["tir_db"]):
                gain = np.sqrt(
                    ref_target_power / ref_interferer_power / 10 ** (float(requested_tir) / 10)
                )
                case_id = f"p{pair_index:02d}_r{room['name']}_t{tir_index}"
                for geo in geometries:
                    name = geo.name
                    clean = target_rendered[name]
                    scaled_interferer = gain * interferer_rendered[name]
                    mixed = clean + scaled_interferer
                    target_power = float(np.mean(clean[:, active_mask] ** 2))
                    interference_power = float(np.mean(scaled_interferer[:, active_mask] ** 2))
                    achieved_tir = 10 * np.log10(target_power / interference_power)
                    target_az = float(room["target"]["azimuth_deg"])
                    interferer_az = float(room["interferer"]["azimuth_deg"])
                    (mixed_errors, clean_errors, closer) = ([], [], [])
                    for frame_index in selected:
                        start = int(starts[frame_index])
                        (clean_az, _) = estimators[name].estimate(clean[:, start : start + frame])
                        (mixed_az, confidence) = estimators[name].estimate(
                            mixed[:, start : start + frame]
                        )
                        target_error = circular_error_deg(mixed_az, target_az)
                        interferer_error = circular_error_deg(mixed_az, interferer_az)
                        baseline_error = circular_error_deg(clean_az, target_az)
                        mixed_errors.append(target_error)
                        clean_errors.append(baseline_error)
                        closer.append(target_error < interferer_error)
                        frame_rows.append(
                            {
                                "case_id": case_id,
                                "pair_id": pair["id"],
                                "room": room["name"],
                                "requested_tir_db": requested_tir,
                                "achieved_tir_db": round(float(achieved_tir), 5),
                                "geometry": name,
                                "geometry_evidence": geo.evidence,
                                "target_utterance_id": pair["target"],
                                "target_speaker_id": target_meta["speaker_id"],
                                "target_sha256": target_meta["sha256"],
                                "interferer_utterance_id": pair["interferer"],
                                "interferer_speaker_id": interferer_meta["speaker_id"],
                                "interferer_sha256": interferer_meta["sha256"],
                                "pair_seed": pair_seed,
                                "target_azimuth_deg": target_az,
                                "interferer_azimuth_deg": interferer_az,
                                "frame_index": int(frame_index),
                                "frame_start_s": start / rate,
                                "oracle_target_active": True,
                                "oracle_interferer_active": True,
                                "clean_estimate_deg": clean_az,
                                "mixed_estimate_deg": mixed_az,
                                "clean_target_error_deg": baseline_error,
                                "mixed_target_error_deg": target_error,
                                "mixed_interferer_error_deg": interferer_error,
                                "mixed_estimate_closer_to_target": target_error < interferer_error,
                                "mixed_srp_confidence": confidence,
                            }
                        )
                    scene_rows.append(
                        {
                            "case_id": case_id,
                            "pair_id": pair["id"],
                            "room": room["name"],
                            "requested_tir_db": requested_tir,
                            "achieved_tir_db": round(float(achieved_tir), 5),
                            "geometry": name,
                            "geometry_evidence": geo.evidence,
                            "target_utterance_id": pair["target"],
                            "target_speaker_id": target_meta["speaker_id"],
                            "target_sha256": target_meta["sha256"],
                            "interferer_utterance_id": pair["interferer"],
                            "interferer_speaker_id": interferer_meta["speaker_id"],
                            "interferer_sha256": interferer_meta["sha256"],
                            "pair_seed": pair_seed,
                            "target_azimuth_deg": target_az,
                            "interferer_azimuth_deg": interferer_az,
                            "target_xyz_m": json.dumps(_source_xyz(room, "target")),
                            "interferer_xyz_m": json.dumps(_source_xyz(room, "interferer")),
                            "interferer_gain_common_to_arrays": round(float(gain), 8),
                            "n_total_oracle_overlap_windows": int(len(overlapping)),
                            "n_selected_oracle_overlap_windows": int(len(selected)),
                            "clean_target_mae_deg": round(float(np.mean(clean_errors)), 5),
                            "mixed_target_mae_deg": round(float(np.mean(mixed_errors)), 5),
                            "mae_increase_deg": round(
                                float(np.mean(mixed_errors) - np.mean(clean_errors)), 5
                            ),
                            "mixed_target_p90_deg": round(
                                float(np.percentile(mixed_errors, 90)), 5
                            ),
                            "mixed_within_10deg_fraction": round(
                                float(np.mean(np.asarray(mixed_errors) <= 10)), 5
                            ),
                            "mixed_closer_to_target_fraction": round(float(np.mean(closer)), 5),
                        }
                    )
                print(
                    f"{case_id}: {pair['target']} + {pair['interferer']}; {len(selected)} overlapping windows, {len(geometries)} arrays",
                    flush=True,
                )
    grouped: dict[tuple, list[dict]] = defaultdict(list)
    for row in scene_rows:
        grouped[row["room"], row["requested_tir_db"], row["geometry"]].append(row)
    condition_rows = []
    for (room, tir, geometry), rows in sorted(grouped.items()):
        condition_rows.append(
            {
                "room": room,
                "requested_tir_db": tir,
                "geometry": geometry,
                "n_distinct_utterance_pairs": len(rows),
                "mean_achieved_tir_db": round(
                    float(np.mean([r["achieved_tir_db"] for r in rows])), 5
                ),
                "mean_scene_clean_mae_deg": round(
                    float(np.mean([r["clean_target_mae_deg"] for r in rows])), 5
                ),
                "mean_scene_mixed_mae_deg": round(
                    float(np.mean([r["mixed_target_mae_deg"] for r in rows])), 5
                ),
                "median_scene_mixed_mae_deg": round(
                    float(np.median([r["mixed_target_mae_deg"] for r in rows])), 5
                ),
                "mean_scene_mae_increase_deg": round(
                    float(np.mean([r["mae_increase_deg"] for r in rows])), 5
                ),
                "mean_scene_closer_to_target_fraction": round(
                    float(np.mean([r["mixed_closer_to_target_fraction"] for r in rows])), 5
                ),
            }
        )
    _write_csv(output / "frames.csv", frame_rows)
    _write_csv(output / "scene_summary.csv", scene_rows)
    _write_csv(output / "condition_summary.csv", condition_rows)
    manifest = {
        "experiment": "static_spatial_two_speaker_pilot",
        "config_path": str(config_path),
        "config_sha256": _sha256(config_path),
        "subset_manifest_path": str(subset_manifest_path),
        "subset_manifest_sha256": _sha256(subset_manifest_path),
        "seed": config["seed"],
        "sample_rate_hz": rate,
        "window_ms": config["window_ms"],
        "hop_ms": config["hop_ms"],
        "speech_seconds": config["speech_seconds"],
        "max_frames_per_scene": config["max_frames_per_scene"],
        "frame_selection": "up to max_frames_per_scene evenly spaced windows where both source waveforms are oracle-active; 20 dB below each source's maximum window energy",
        "tir_reference": "one common interferer gain calibrated on UMA-16 mean mic power over all oracle target-active samples; achieved per-array TIR recorded separately",
        "geometries": [
            {
                "name": geo.name,
                "evidence": geo.evidence,
                "xyz_m": geo.xyz_m.tolist(),
                "aperture_m": geo.aperture_m,
            }
            for geo in geometries
        ],
        "rooms": [
            {
                **room,
                "target_xyz_m": _source_xyz(room, "target"),
                "interferer_xyz_m": _source_xyz(room, "interferer"),
            }
            for room in config["rooms"]
        ],
        "pairs": pair_metadata,
        "versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "soundfile": sf.__version__,
            "pyroomacoustics": pra.__version__,
        },
        "limits": [
            "UMA-8 seven-mic equal-angle ring is an assumed proxy, not verified hardware coordinates or channel map.",
            "Static rectangular rooms and ideal omnidirectional microphones; no robot body, movement, motor or footstep recording.",
            "Only oracle overlapping target/interferer windows are evaluated; no-target/interferer-only false alarms cannot be inferred without a deployed VAD and threshold.",
            "Overlapping frames are correlated; scene summaries average frames before aggregating speech pairs.",
        ],
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        f"Wrote {len(frame_rows)} frames, {len(scene_rows)} scene rows, {len(condition_rows)} condition rows to {output}"
    )


def run(args):
    return run_pilot(args.config, args.subset_manifest, args.output)


def configure_parser(parser):
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--subset-manifest", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    return parser
