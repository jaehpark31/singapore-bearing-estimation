"""Fixed and moving polygonal rooms with independent computation and visualization."""

from __future__ import annotations

import json
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy.signal import fftconvolve

from bearing_estimation.acoustics.moving import render_weighted_rirs, snapshot_knots
from bearing_estimation.acoustics.paths import make_room, plane_ray, visible_segment, wall_ray
from bearing_estimation.audio.waveforms import add_noise, load_mono, tile_to_length
from bearing_estimation.estimators.mel import MelWeightedSRP
from bearing_estimation.estimators.pra import PraSRP
from bearing_estimation.estimators.srp import SRPPhat
from bearing_estimation.evaluation.metrics import circular_error_deg
from bearing_estimation.geometry.arrays import uma16_v2_documented, uma8_proxy
from bearing_estimation.geometry.scenes import local_bearing, positions
from bearing_estimation.io.files import select_speech, sha256
from bearing_estimation.io.tables import write_csv


def snapshot(scene, geometry, fs, time_s):
    room = make_room(scene, fs)
    _, source, _, microphones = positions(scene, time_s, geometry)
    if not room.is_inside(source) or not all(room.is_inside(p) for p in microphones):
        raise ValueError(f"{scene['name']}: source or microphone outside room at {time_s}s")
    room.add_source(source)
    room.add_microphone_array(microphones.T)
    room.compute_rir()
    return {
        geometry.name: [np.asarray(room.rir[i][0], dtype=float) for i in range(geometry.channels)]
    }


def rays_at(room, center, source, scene):
    """Return the valid first-order illustrative subset; intensities are not modeled."""
    rays = []
    if visible_segment(room, center, source):
        rays.append({"label": "direct", "hit_m": None})
    for label, height in (("floor", 0), ("ceiling", scene["height"])):
        hit = plane_ray(room, center, source, 2, height)
        if hit is not None:
            rays.append({"label": label, "hit_m": hit.tolist()})
    outline = np.asarray(scene["outline"], dtype=float)
    walls = []
    for index, (a, b) in enumerate(zip(outline, np.roll(outline, -1, axis=0))):
        hit = wall_ray(room, center, source, a, b, scene["height"])
        if hit is not None:
            length = np.linalg.norm(center - hit) + np.linalg.norm(source - hit)
            walls.append((length, index, hit))
    for _, index, hit in sorted(walls, key=lambda item: item[0])[:2]:
        rays.append({"label": f"wall {index + 1}", "hit_m": hit.tolist()})
    return rays


def run_case(scene, geometry, speech, config, methods, folder):
    fs, size, hop = (config[k] for k in ("sample_rate_hz", "frame_samples", "hop_samples"))
    folder.mkdir(parents=True, exist_ok=True)
    dry = tile_to_length(load_mono(speech, fs), int(config["duration_s"] * fs))
    if scene.get("fixed_source", False):
        knots = np.array([0])
        rirs = snapshot(scene, geometry, fs, 0)
        clean = np.stack(
            [fftconvolve(dry, rir, mode="full")[: len(dry)] for rir in rirs[geometry.name]]
        )
    else:
        knots = snapshot_knots(len(dry), fs, scene["rir_update_ms"])
        snapshots = [snapshot(scene, geometry, fs, knot / fs) for knot in knots]
        clean = render_weighted_rirs(dry, knots, snapshots, [geometry])[geometry.name][
            :, : len(dry)
        ]
    starts = np.arange(0, len(dry) - size + 1, hop)
    poses = [positions(scene, (start + size / 2) / fs, geometry) for start in starts]
    energy = []
    for start, (center, source, _, _) in zip(starts, poses):
        delay = round(np.linalg.norm(source - center) / 343 * fs)
        lo = max(0, start - delay)
        energy.append(np.mean(dry[lo : lo + size] ** 2))
    energy = np.asarray(energy)
    active = energy >= max(energy.max() * 0.01, 1e-8)
    mask = np.zeros(len(dry), dtype=bool)
    for start in starts[active]:
        mask[start : start + size] = True
    seed = scene.get("noise_seed", scene["speaker_index"] + 97245)
    mixed = add_noise(clean, "white", scene["snr_db"], seed, fs, mask)
    baseline = SRPPhat(geometry, fs, size, config["grid_deg"], tuple(config["band_hz"]))
    mel = MelWeightedSRP(baseline)
    pra_model = (
        PraSRP(geometry, fs, size, config["grid_deg"], config["band_hz"])
        if "pra" in methods
        else None
    )
    rows, maps, ray_records = [], {method: [] for method in methods}, {}
    room = make_room(scene, fs)
    scene_id = f"{geometry.channels}mic_{scene['name']}"
    for index, (start, pose) in enumerate(zip(starts, poses)):
        center, source, yaw, _ = pose
        time_s = float((start + size / 2) / fs)
        truth = local_bearing(center, source, yaw)
        frame = mixed[:, start : start + size]
        outcomes = {}
        order = methods[index % len(methods) :] + methods[: index % len(methods)]
        for method in order:
            begin = perf_counter()
            if method == "pra":
                pred, score = pra_model.estimate(frame)
                weights = np.zeros(size // 2 + 1)
            else:
                pred, score, weights = mel.estimate(frame, method)
            outcomes[method] = (pred, score, weights, (perf_counter() - begin) * 1000)
        ray_records[str(index)] = rays_at(room, center, source, scene)
        for method in methods:
            pred, score, weights, elapsed = outcomes[method]
            rows.append(
                dict(
                    scene=scene_id,
                    geometry=geometry.name,
                    method=method,
                    frame_index=index,
                    time_s=time_s,
                    active=bool(active[index]),
                    truth_deg=truth,
                    estimated_deg=pred,
                    error_deg=circular_error_deg(pred, truth) if active[index] else "",
                    selected_bins=int(np.count_nonzero(weights)),
                    estimator_ms=elapsed,
                    array_x_m=float(center[0]),
                    array_y_m=float(center[1]),
                    array_z_m=float(center[2]),
                    yaw_deg=yaw,
                    source_x_m=float(source[0]),
                    source_y_m=float(source[1]),
                    source_z_m=float(source[2]),
                )
            )
            maps[method].append(score)
    write_csv(folder / "frames.csv", rows)
    np.savez_compressed(
        folder / "srp_maps.npz",
        grid_deg=baseline.grid,
        **{method: np.asarray(score) for method, score in maps.items()},
    )
    (folder / "rays.json").write_text(json.dumps(ray_records, indent=2) + "\n")
    manifest = dict(
        scene=scene,
        scene_id=scene_id,
        configuration=config,
        sample_rate_hz=fs,
        frame_samples=size,
        hop_samples=hop,
        speech_file=str(speech),
        speech_sha256=sha256(speech),
        methods=methods,
        noise_seed=seed,
        rir_snapshots=len(knots),
        geometry=dict(
            name=geometry.name, evidence=geometry.evidence, xyz_m=geometry.xyz_m.tolist()
        ),
        ray_policy="Visibility-checked direct/floor/ceiling/up to two sidewall first-order paths; no amplitudes",
        scope="Single utterance and scripted scene; ideal omni microphones; no diffraction or robot body; no population inference",
    )
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    summary = []
    for method in methods:
        selected = [r for r in rows if r["method"] == method and r["active"]]
        errors = np.asarray([r["error_deg"] for r in selected])
        summary.append(
            dict(
                scene=scene_id,
                geometry=geometry.name,
                method=method,
                active_frames=len(errors),
                active_mae_deg=float(errors.mean()),
                active_p90_error_deg=float(np.percentile(errors, 90)),
                active_within_10deg=float(np.mean(errors <= 10)),
            )
        )
    write_csv(folder / "summary.csv", summary)
    print("Completed scene", scene_id, "methods", ", ".join(methods), flush=True)
    return summary


def run(args):
    config = json.loads(args.config.read_text())
    scenes = config["scenes"]
    if args.scene:
        requested = set(args.scene)
        scenes = [scene for scene in scenes if scene["name"] in requested]
        if {scene["name"] for scene in scenes} != requested:
            raise ValueError("Unknown or duplicated --scene name")
    elif args.suite == "mel":
        scenes = [scene for scene in scenes if scene["name"] != "L_room"]
    methods = tuple(
        args.methods
        or (["pra"] if args.suite == "meeting" else ["baseline", "mel_hard", "mel_soft"])
    )
    files = select_speech([str(args.data / "audio/**/*.flac")], 8)
    seven = uma8_proxy(36, seed=config["geometry_seed"])
    sixteen = uma16_v2_documented()
    all_summary = []
    for scene in scenes:
        if args.geometry == "suite":
            geometries = [seven, sixteen] if scene.get("fixed_source", False) else [seven]
        else:
            geometries = {"7": [seven], "16": [sixteen], "both": [seven, sixteen]}[args.geometry]
        for geometry in geometries:
            folder = args.output / f"{geometry.channels}mic_{scene['name']}"
            all_summary.extend(
                run_case(scene, geometry, files[scene["speaker_index"]], config, methods, folder)
            )
    write_csv(args.output / "summary.csv", all_summary)


def configure_parser(parser):
    parser.add_argument("--config", type=Path, default=Path("configs/scenes.json"))
    parser.add_argument(
        "--data", type=Path, default=Path("data/fixtures/librispeech_dev_clean_subset")
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--suite", choices=["mel", "meeting"], default="mel")
    parser.add_argument("--scene", action="append")
    parser.add_argument("--geometry", choices=["suite", "7", "16", "both"], default="suite")
    parser.add_argument("--methods", choices=["baseline", "pra", "mel_hard", "mel_soft"], nargs="+")
    return parser
