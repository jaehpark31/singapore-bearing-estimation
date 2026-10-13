"""Condition-table CLI for reproducible static-source array comparisons."""

from __future__ import annotations
import argparse
import glob
import hashlib
import json
import platform
from pathlib import Path
from time import perf_counter
import numpy as np
from scipy import __version__ as scipy_version
from soundfile import __version__ as soundfile_version
from bearing_estimation import __version__
from bearing_estimation.audio.waveforms import add_noise, load_mono, tile_to_length
from bearing_estimation.geometry.arrays import Geometry, uma16_v2_documented, uma8_proxy
from bearing_estimation.acoustics.shoebox import build_shared_shoebox_rirs, convolve_shared_rirs
from bearing_estimation.estimators.srp import SRPPhat
from bearing_estimation.evaluation.metrics import circular_error_deg
from bearing_estimation.io.files import sha256 as _hash
from bearing_estimation.io.tables import write_csv as _write_csv
from bearing_estimation.evaluation.static_aggregation import _summarize
from bearing_estimation.io.provenance import package_code_hashes

FIELDS = (
    "case_id",
    "condition",
    "speaker_id",
    "speech_file",
    "geometry",
    "geometry_evidence",
    "estimator_geometry",
    "room_m",
    "absorption",
    "max_order",
    "azimuth_deg",
    "elevation_deg",
    "distance_m",
    "array_height_m",
    "noise_type",
    "snr_db",
    "noise_seed",
    "frame_index",
    "frame_start_s",
    "oracle_speech_active",
    "estimated_azimuth_deg",
    "error_deg",
    "confidence",
    "frame_snr_db",
    "estimate_ms",
    "rir_compute_ms",
)


def _files(patterns: list[str], limit: int | None, one_per_parent: bool = False) -> list[Path]:
    paths = sorted(
        {Path(p).resolve() for pattern in patterns for p in glob.glob(pattern, recursive=True)}
    )
    paths = [p for p in paths if p.suffix.lower() in {".flac", ".wav"}]
    if one_per_parent:
        first_by_parent: dict[Path, Path] = {}
        for path in paths:
            first_by_parent.setdefault(path.parent, path)
        paths = list(first_by_parent.values())
    if limit is not None:
        paths = paths[:limit]
    if not paths:
        raise ValueError("no FLAC/WAV files matched --speech-glob")
    return paths


def _geometries(args: argparse.Namespace) -> tuple[list[Geometry], dict[str, Geometry]]:
    geos = [uma16_v2_documented()]
    nominal = {geos[0].name: geos[0]}
    for radius in args.uma8_radius_mm:
        for rotation in args.uma8_rotation_deg:
            for jitter in args.uma8_angular_jitter_deg:
                actual = uma8_proxy(radius, rotation, jitter, args.seed)
                geos.append(actual)
                nominal[actual.name] = uma8_proxy(radius, rotation, 0, args.seed)
    names = [g.name for g in geos]
    if len(names) != len(set(names)):
        raise ValueError("duplicate geometry sweep values")
    return (geos, nominal)


def _conditions(path: Path, limit: int | None) -> list[dict]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list) or not raw:
        raise ValueError("conditions file must contain a nonempty JSON list")
    if limit is not None:
        raw = raw[:limit]
    names = []
    for item in raw:
        required = {
            "name",
            "room_m",
            "absorption",
            "max_order",
            "azimuth_deg",
            "elevation_deg",
            "distance_m",
            "array_height_m",
            "noise_type",
            "snr_db",
        }
        missing = required - item.keys()
        if missing:
            raise ValueError(f"condition missing {sorted(missing)}")
        if item["noise_type"] not in {"none", "white", "pink", "tonal", "impulsive"}:
            raise ValueError(f"unsupported noise type: {item['noise_type']}")
        names.append(item["name"])
    if len(names) != len(set(names)):
        raise ValueError("condition names must be unique")
    return raw


def run(args: argparse.Namespace) -> None:
    import pyroomacoustics as pra

    conditions = _conditions(args.conditions, args.limit_conditions)
    files = _files(args.speech_glob, args.max_speech_files, args.one_per_parent)
    (geos, nominal) = _geometries(args)
    args.output.mkdir(parents=True, exist_ok=True)
    sample_rate = args.sample_rate_hz
    frame_samples = round(sample_rate * args.window_ms / 1000)
    hop_samples = round(sample_rate * args.hop_ms / 1000)
    if frame_samples < 8 or hop_samples < 1 or args.speech_seconds <= args.window_ms / 1000:
        raise ValueError("invalid frame, hop, or speech duration")
    estimator_geos = {
        g.name: nominal[g.name] if args.estimator_use_nominal_ring else g for g in geos
    }
    estimators = {
        g.name: SRPPhat(estimator_geos[g.name], sample_rate, frame_samples, args.grid_deg)
        for g in geos
    }
    speech_samples = round(sample_rate * args.speech_seconds)
    frames: list[dict] = []
    rir_cache: dict[tuple, tuple[dict, float]] = {}
    for file_index, path in enumerate(files):
        source = tile_to_length(load_mono(path, sample_rate), speech_samples)
        clean_cache: dict[tuple, dict[str, np.ndarray]] = {}
        for condition_index, condition in enumerate(conditions):
            case_id = f"f{file_index:03d}_c{condition_index:03d}"
            acoustic_key = (
                *tuple(condition["room_m"]),
                condition["absorption"],
                condition["max_order"],
                condition["azimuth_deg"],
                condition["elevation_deg"],
                condition["distance_m"],
                condition["array_height_m"],
                sample_rate,
            )
            if acoustic_key not in rir_cache:
                rir_cache[acoustic_key] = build_shared_shoebox_rirs(
                    geos,
                    tuple(condition["room_m"]),
                    float(condition["absorption"]),
                    int(condition["max_order"]),
                    float(condition["azimuth_deg"]),
                    float(condition["elevation_deg"]),
                    float(condition["distance_m"]),
                    float(condition["array_height_m"]),
                    sample_rate,
                )
            (rirs, rir_ms) = rir_cache[acoustic_key]
            if acoustic_key not in clean_cache:
                clean_cache[acoustic_key] = convolve_shared_rirs(geos, source, rirs)
            clean = clean_cache[acoustic_key]
            starts = np.arange(0, speech_samples - frame_samples + 1, hop_samples)
            direct_delay = round(float(condition["distance_m"]) / 343 * sample_rate)
            energy = []
            for start in starts:
                source_start = max(0, start - direct_delay)
                excerpt = source[source_start : source_start + frame_samples]
                energy.append(float(np.mean(excerpt**2)))
            energy = np.asarray(energy)
            active = energy >= max(float(energy.max()) * 0.01, 1e-08)
            active_mask = np.zeros(speech_samples, dtype=bool)
            for start in starts[active]:
                active_mask[start : start + frame_samples] = True
            noise_key = json.dumps(
                {
                    "azimuth_deg": condition["azimuth_deg"],
                    "elevation_deg": condition["elevation_deg"],
                    "distance_m": condition["distance_m"],
                    "noise_type": condition["noise_type"],
                },
                sort_keys=True,
            )
            noise_offset = int.from_bytes(hashlib.sha256(noise_key.encode()).digest()[:8], "big")
            base_seed = (args.seed + file_index * 100003 + noise_offset) % 2**63
            perturbed = {
                g.name: add_noise(
                    clean[g.name],
                    condition["noise_type"],
                    condition["snr_db"],
                    base_seed,
                    sample_rate,
                    active_mask,
                )
                for g in geos
            }
            selected = np.flatnonzero(active)
            if args.max_frames_per_case is not None and len(selected) > args.max_frames_per_case:
                indices = np.rint(
                    np.linspace(0, len(selected) - 1, args.max_frames_per_case)
                ).astype(int)
                selected = selected[indices]
            if len(selected) == 0:
                raise ValueError(f"no active speech windows in {path}")
            if args.include_inactive_frames:
                inactive = np.flatnonzero(~active)
                selected = np.sort(
                    np.concatenate((selected, inactive[: args.include_inactive_frames]))
                )
            for frame_index in selected:
                start = int(starts[frame_index])
                for geo in geos:
                    frame = perturbed[geo.name][:, start : start + frame_samples]
                    clean_frame = clean[geo.name][:, start : start + frame_samples]
                    noise_frame = frame - clean_frame
                    noise_power = float(np.mean(noise_frame**2))
                    frame_snr_db = (
                        10 * np.log10(float(np.mean(clean_frame**2)) / noise_power)
                        if noise_power > 0
                        else ""
                    )
                    t0 = perf_counter()
                    (estimate, confidence) = estimators[geo.name].estimate(frame)
                    estimate_ms = (perf_counter() - t0) * 1000
                    truth = float(condition["azimuth_deg"])
                    is_active = bool(active[frame_index])
                    frames.append(
                        {
                            "case_id": case_id,
                            "condition": condition["name"],
                            "speaker_id": path.parent.name,
                            "speech_file": str(path),
                            "geometry": geo.name,
                            "geometry_evidence": geo.evidence,
                            "estimator_geometry": estimator_geos[geo.name].name,
                            "room_m": json.dumps(condition["room_m"]),
                            "absorption": condition["absorption"],
                            "max_order": condition["max_order"],
                            "azimuth_deg": truth,
                            "elevation_deg": condition["elevation_deg"],
                            "distance_m": condition["distance_m"],
                            "array_height_m": condition["array_height_m"],
                            "noise_type": condition["noise_type"],
                            "snr_db": condition["snr_db"],
                            "noise_seed": base_seed,
                            "frame_index": int(frame_index),
                            "frame_start_s": start / sample_rate,
                            "oracle_speech_active": is_active,
                            "estimated_azimuth_deg": estimate,
                            "error_deg": circular_error_deg(estimate, truth) if is_active else "",
                            "confidence": confidence,
                            "frame_snr_db": frame_snr_db,
                            "estimate_ms": estimate_ms,
                            "rir_compute_ms": rir_ms,
                        }
                    )
            print(
                f"{case_id}: {path.name}, {condition['name']}, {len(selected)} windows, {len(geos)} arrays"
            )
    (summaries, paired) = _summarize(frames, geos)
    _write_csv(args.output / "frames.csv", frames, FIELDS)
    _write_csv(args.output / "summary.csv", summaries)
    _write_csv(args.output / "paired_utterances.csv", paired)
    manifest = {
        "experiment_version": __version__,
        "conditions_file": str(args.conditions.resolve()),
        "conditions_sha256": _hash(args.conditions),
        "speech_files_sha256": {str(path): _hash(path) for path in files},
        "seed": args.seed,
        "sample_rate_hz": sample_rate,
        "noise_seed_rule": "base seed + file index*100003 + SHA256(azimuth,elevation,distance,noise type), modulo 2^63; same waveform across room/SNR contrasts",
        "one_per_parent_selection": args.one_per_parent,
        "unique_acoustic_fields": len(rir_cache),
        "window_ms": args.window_ms,
        "hop_ms": args.hop_ms,
        "window_samples": frame_samples,
        "hop_samples": hop_samples,
        "grid_deg": args.grid_deg,
        "speech_seconds": args.speech_seconds,
        "geometry_calibration_mode": "nominal_equal_angle_ring_for_proxy"
        if args.estimator_use_nominal_ring
        else "exact_simulated_geometry_known_to_estimator",
        "max_frames_per_case": args.max_frames_per_case,
        "frame_selection_method": "up to max_frames_per_case evenly spaced over all oracle-active windows in the first speech_seconds of each file",
        "geometries": [
            {
                "name": g.name,
                "evidence": g.evidence,
                "description": g.description,
                "xyz_m": g.xyz_m.tolist(),
                "aperture_m": g.aperture_m,
            }
            for g in geos
        ],
        "versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "scipy": scipy_version,
            "soundfile": soundfile_version,
            "pyroomacoustics": pra.__version__,
        },
        "core_source_sha256": package_code_hashes(),
        "timing_scope": "estimate_ms excludes audio input, resampling, room RIR generation, convolution, USB, VAD, ROS",
        "rir_timing_scope": "rir_compute_ms is a per-unique-acoustic-field setup duration repeated as metadata on its frame rows; RIRs are cached across files and noise conditions",
        "signal_scope": "supplied mono WAV/FLAC waveform; simulated 3D shoebox RIR; ideal omni receivers and additive independent-channel noise",
        "source_label": args.source_label,
        "snr_reference": "power across oracle-active rendered samples and all physical mics, separately normalized per geometry",
        "frame_snr_definition": "per-frame clean target power / added noise power across all physical mics; undefined for noise_type none",
        "notes": [
            "UMA-8 proxy has assumed equal-angle seven-microphone ring, not verified product coordinates.",
            "SNR is target clean / added noise power on oracle-active samples, averaged across each array's physical microphones.",
            "Oracle speech activity uses source-waveform energy. It is not a deployed VAD.",
            "Adjacent frames are correlated; paired_utterances.csv aggregates them by file.",
        ],
    }
    (args.output / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(
        f"Wrote {len(frames)} frame records, {len(summaries)} summaries, {len(paired)} paired utterances to {args.output}"
    )


def configure_parser(parser):
    parser.add_argument("--conditions", required=True, type=Path, help="JSON condition list")
    parser.add_argument(
        "--speech-glob", required=True, action="append", help="glob for FLAC/WAV; may repeat"
    )
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--seed", type=int, default=23)
    parser.add_argument("--sample-rate-hz", type=int, default=48000)
    parser.add_argument("--window-ms", type=float, default=40)
    parser.add_argument("--hop-ms", type=float, default=20)
    parser.add_argument("--grid-deg", type=float, default=2)
    parser.add_argument("--speech-seconds", type=float, default=2)
    parser.add_argument(
        "--source-label",
        default="user_supplied_waveform",
        help="declared provenance label in manifest",
    )
    parser.add_argument("--max-speech-files", type=int)
    parser.add_argument(
        "--one-per-parent",
        action="store_true",
        help="select the first sorted file per immediate parent directory (speaker in the supplied subset)",
    )
    parser.add_argument("--limit-conditions", type=int)
    parser.add_argument("--max-frames-per-case", type=int, default=10)
    parser.add_argument("--include-inactive-frames", type=int, default=0)
    parser.add_argument("--uma8-radius-mm", type=float, nargs="+", default=[30, 38])
    parser.add_argument("--uma8-rotation-deg", type=float, nargs="+", default=[0])
    parser.add_argument("--uma8-angular-jitter-deg", type=float, nargs="+", default=[0])
    parser.add_argument(
        "--estimator-use-nominal-ring",
        action="store_true",
        help="render proxy with angular jitter but estimate using equal-angle ring; example geometry calibration mismatch",
    )
    return parser
