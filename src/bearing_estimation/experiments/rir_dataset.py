"""Sample shoebox rooms with box obstacles and label source/array cases for an FDTD RIR dataset.

Two layouts share the labelling and outputs:

* ``random``: room size/aspect, per-surface materials, 0–N floor-standing boxes and panels,
  sources and array poses drawn from one seed; array poses are kept to meet path-class quotas.
* ``open``: a distant source over open ground with one obstacle near the line of sight; the
  FDTD domain's sides and top are absorbing and sized so their reflections fall after the
  response (``geometry/open_space.py``); each source gets its own response length.

Cases whose source and array are fully separated (``blocked``) or that need double
diffraction across two boxes (``unsupported``) are excluded. The only source signal is the
recorded dataset's canonical playback WAV; this stage records its identity but renders no audio.
Outputs: ``scenes.json``, ``cases.csv`` and per-source PFFDTD inputs under ``fdtd/``.
"""

from __future__ import annotations
import json
from dataclasses import asdict
from pathlib import Path
import numpy as np
from bearing_estimation.acoustics.measured import room_coordinates
from bearing_estimation.geometry.obstacles import Box, classify
from bearing_estimation.geometry.open_space import OPEN_FACES, open_domain
from bearing_estimation.io.integrity import verify_identity
from bearing_estimation.io.pffdtd import OCTAVES_11_HZ, RIGID, model_json, octave_absorption
from bearing_estimation.io.recordings import read_channel_geometry
from bearing_estimation.io.tables import write_csv

EXCLUDED = ("blocked", "unsupported")
OPEN_SURFACES = tuple(OPEN_FACES)
SPEED_OF_SOUND_FDTD_M_S = 343.2  # PFFDTD at 20 °C; sets its grid spacing c / (fmax · PPW)
SURFACES = {
    "floor": "floor",
    "ceiling": "ceiling",
    "wall_x0": "walls",
    "wall_x1": "walls",
    "wall_y0": "walls",
    "wall_y1": "walls",
}


def configure_parser(parser):
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)


def realworld_source(config_source):
    """The recorded dataset's canonical stimulus, identified by the dataset file registry."""
    dataset = Path(config_source["dataset"])
    if dataset.resolve().relative_to(Path.cwd().resolve()).parts[:2] != ("data", "realworld"):
        raise ValueError("source signals must come from a data/realworld dataset")
    data = json.loads(dataset.read_text())
    wav = data["stimulus"]["wav"]
    entry = next(item for item in data["files"] if item["path"] == wav)
    status = verify_identity(dataset.parent / wav, entry["sha256"], entry["bytes"], True)
    return dict(
        dataset=str(dataset),
        wav=str(dataset.parent / wav),
        sha256=entry["sha256"],
        bytes=entry["bytes"],
        content_status=status,
        content_interval_s=data["stimulus"].get("content_interval_s"),
        rights_status=data["stimulus"].get("rights_status"),
    )


def absorption_of(name, config):
    """11-band Sabine coefficients: the config's ``custom_materials`` entry, else the
    pyroomacoustics database (end bands held)."""
    custom = config.get("custom_materials", {})
    return [float(a) for a in custom[name]] if name in custom else octave_absorption(name)


def _signed_offset(a, b):
    return float((a - b + 180) % 360 - 180) if np.isfinite(a) else float("nan")


def label_case(
    geometry, room_m, boxes, center, yaw_deg, source, min_aperture_m, mic_margin_m, open_surfaces=()
):
    """Pose record and path labels, or None when a microphone or the source is unusable."""
    try:
        (microphones, pose) = room_coordinates(geometry, room_m, center, yaw_deg, source)
    except ValueError:
        return None
    points = [*microphones, np.asarray(source, float)]
    if any(box.contains(p, mic_margin_m) for box in boxes for p in points):
        return None
    labels = classify(source, center, room_m, boxes, min_aperture_m, open_surfaces=open_surfaces)
    labels["edge_offset_from_direct_deg"] = _signed_offset(
        labels["edge_arrival_azimuth_deg"], labels["direct_azimuth_deg"]
    )
    labels["first_wall_offset_from_direct_deg"] = _signed_offset(
        labels["first_wall_path_azimuth_deg"], labels["direct_azimuth_deg"]
    )
    return microphones, pose, labels


def _uniform(rng, bounds):
    return float(rng.uniform(*bounds))


def sample_boxes(rng, room_m, config):
    spec = config["obstacles"]
    gap = config["clearance"]
    boxes = []
    for _ in range(int(rng.integers(spec["count"][0], spec["count"][1] + 1))):
        kind = str(rng.choice(sorted(spec["kinds"])))
        shape = spec["kinds"][kind]
        (width, depth) = (_uniform(rng, shape["width_m"]), _uniform(rng, shape["depth_m"]))
        height = min(_uniform(rng, shape["height_m"]), room_m[2] - gap["ceiling_m"])
        radius = np.hypot(width, depth) / 2
        material = str(rng.choice(config["materials"]["obstacles"]))
        for _ in range(100):
            center = (rng.uniform(0, room_m[0]), rng.uniform(0, room_m[1]))
            box = Box(center, float(rng.uniform(0, 180)), width, depth, height, material)
            corners = box.footprint()
            inside = np.all(corners >= gap["wall_m"]) and np.all(
                corners <= np.asarray(room_m[:2]) - gap["wall_m"]
            )
            # ponytail: bounding-circle spacing over-separates boxes; polygon distance if dense rooms matter
            apart = all(
                np.hypot(*np.subtract(center, b.center_xy_m))
                >= radius + np.hypot(b.width_m, b.depth_m) / 2 + gap["box_m"]
                for b in boxes
            )
            if inside and apart:
                boxes.append(box)
                break
    return boxes


def random_scenes(rng, config, geometry):
    room_spec = config["room"]
    total = config["rooms"] * config["sources_per_room"] * config["arrays_per_source"]
    remaining = {name: round(share * total) for name, share in config["class_quota"].items()}
    margin = config["clearance"]["source_box_m"]
    for room_index in range(config["rooms"]):
        length = _uniform(rng, room_spec["length_m"])
        # Draw the aspect ratio only where the width stays above its minimum (no pile-up).
        (low, high) = room_spec["aspect_ratio"]
        high = max(low, min(high, length / room_spec["min_width_m"]))
        width = length / float(rng.uniform(low, high))
        room_m = [length, width, _uniform(rng, room_spec["height_m"])]
        surfaces = {
            surface: str(rng.choice(config["materials"][group]))
            for surface, group in SURFACES.items()
        }
        boxes = sample_boxes(rng, room_m, config)
        sources = []
        for source_index in range(config["sources_per_room"]):
            wall = config["clearance"]["wall_m"]
            for _ in range(200):
                source = np.array(
                    [
                        rng.uniform(wall, room_m[0] - wall),
                        rng.uniform(wall, room_m[1] - wall),
                        _uniform(rng, config["source"]["height_m"]),
                    ]
                )
                if not any(box.contains(source, margin) for box in boxes):
                    break
            else:
                continue
            arrays = []
            for _ in range(config["arrays_per_source"]):
                (chosen, fallback) = (None, None)
                for _ in range(config["max_tries_per_case"]):
                    angle = rng.uniform(0, 2 * np.pi)
                    distance = _uniform(rng, config["array"]["distance_m"])
                    center = np.array(
                        [
                            source[0] + distance * np.cos(angle),
                            source[1] + distance * np.sin(angle),
                            _uniform(rng, config["array"]["height_m"]),
                        ]
                    )
                    if np.any(center[:2] < wall) or np.any(
                        center[:2] > np.asarray(room_m[:2]) - wall
                    ):
                        continue
                    yaw = float(rng.uniform(0, 360))
                    case = label_case(
                        geometry,
                        room_m,
                        boxes,
                        center,
                        yaw,
                        source,
                        config["min_aperture_m"],
                        margin,
                    )
                    if case is None or case[2]["path_class"] in EXCLUDED:
                        continue
                    candidate = (center, yaw, *case)
                    if remaining.get(case[2]["path_class"], 0) > 0:
                        chosen = candidate
                        break
                    fallback = fallback or candidate
                quota_fallback = chosen is None
                chosen = chosen or fallback
                if chosen is None:
                    continue
                remaining[chosen[4]["path_class"]] = remaining.get(chosen[4]["path_class"], 0) - 1
                arrays.append((chosen, quota_fallback))
            sources.append((source, arrays))
        yield dict(room_m=room_m, surface_materials=surfaces, boxes=boxes, sources=sources)


def open_scenes(rng, config, geometry):
    """One distant source and one array pose per scene over open ground, with one obstacle near
    the source–array line. The line runs along +x (source at +x); the obstacle stands across it
    at ``position_fraction`` of the distance from the array, shifted sideways by
    ``lateral_offset_m``. The domain and response length come from :func:`open_domain`; scenes
    whose domain would exceed ``max_cells`` grid cells at the render ``fmax_hz`` are redrawn."""
    spec = config["open"]
    fdtd = config["fdtd"]
    cell = SPEED_OF_SOUND_FDTD_M_S / (fdtd["fmax_hz"] * fdtd["ppw"])
    remaining = {k: round(v * config["scenes"]) for k, v in config["class_quota"].items()}
    for _ in range(config["scenes"]):
        (chosen, fallback) = (None, None)
        for _ in range(config["max_tries_per_case"]):
            distance = _uniform(rng, spec["source"]["distance_m"])
            source = np.array([distance, 0.0, _uniform(rng, spec["source"]["height_m"])])
            center = np.array([0.0, 0.0, _uniform(rng, spec["array"]["height_m"])])
            kind = str(rng.choice(sorted(spec["obstacles"])))
            shape = spec["obstacles"][kind]
            box = Box(
                (
                    _uniform(rng, spec["position_fraction"]) * distance,
                    _uniform(rng, spec["lateral_offset_m"]),
                ),
                90.0 + _uniform(rng, spec["yaw_jitter_deg"]),
                _uniform(rng, shape["width_m"]),
                _uniform(rng, shape["depth_m"]),
                _uniform(rng, shape["height_m"]),
                str(rng.choice(config["materials"]["obstacles"])),
            )
            (low, size, duration) = open_domain(source, [center], [box], spec["window_s"])
            if np.prod(size) / cell**3 > spec["max_cells"]:
                continue
            shift = np.array([*-low, 0.0])
            (source, center) = (source + shift, center + shift)
            box = Box(
                tuple(np.add(box.center_xy_m, shift[:2])),
                box.yaw_deg,
                box.width_m,
                box.depth_m,
                box.height_m,
                box.material,
            )
            yaw = float(rng.uniform(0, 360))
            case = label_case(
                geometry,
                size,
                [box],
                center,
                yaw,
                source,
                config["min_aperture_m"],
                config["clearance"]["source_box_m"],
                OPEN_SURFACES,
            )
            if case is None or case[2]["path_class"] in EXCLUDED:
                continue
            candidate = (size, box, source, duration, (center, yaw, *case))
            if remaining.get(case[2]["path_class"], 0) > 0:
                chosen = candidate
                break
            fallback = fallback or candidate
        quota_fallback = chosen is None
        chosen = chosen or fallback
        if chosen is None:
            continue
        (size, box, source, duration, array) = chosen
        remaining[array[4]["path_class"]] = remaining.get(array[4]["path_class"], 0) - 1
        surfaces = {s: "open" for s in OPEN_SURFACES}
        surfaces["floor"] = str(rng.choice(config["materials"]["ground"]))
        yield dict(
            room_m=size.tolist(),
            surface_materials=surfaces,
            boxes=[box],
            sources=[(source, [(array, quota_fallback)])],
            open_surfaces=list(OPEN_SURFACES),
            duration_s=duration,
        )


def calibrate_scene(rng, config, scene, room_id, custom):
    """Draw a target T10 (log-uniform in ``reverberation.t10_s``, the same at 500 Hz–2 kHz) and
    offset the ``adjust`` surface groups' absorption so PFFDTD should reach it: image-source fit
    with ``corrections`` (PFFDTD/image-source T10 ratios from the recorded-room calibration;
    approximate for other rooms). Calibrated materials are named ``<material>@<room-id>``."""
    from bearing_estimation.acoustics.calibration import calibrate, offset_absorption

    spec = config["reverberation"]
    target = float(np.exp(rng.uniform(*np.log(spec["t10_s"]))))
    surfaces = scene["surface_materials"]
    adjust = {s for s, group in SURFACES.items() if group in spec["adjust"]}
    absorption = {m: absorption_of(m, config) for m in set(surfaces.values())}
    pairs = [(src, [a[0][0] for a in arrays]) for src, arrays in scene["sources"] if arrays]
    corrections = {int(b): float(k) for b, k in spec.get("corrections", {}).items()}
    fit = calibrate(
        scene["room_m"],
        surfaces,
        absorption,
        pairs,
        dict.fromkeys((500, 1000, 2000), target),
        adjust,
        corrections,
    )
    offsets = {b: r["delta_alpha"] for b, r in fit.items()}
    renamed = {}
    for surface in adjust:
        name = f"{surfaces[surface]}@{room_id}"
        custom[name] = offset_absorption(absorption[surfaces[surface]], offsets)
        renamed[surface] = name
    scene = dict(scene, surface_materials=surfaces | renamed)
    return (scene, dict(target_t10_s=target, corrections=corrections, bands=fit))


def run(args):
    config = json.loads(args.config.read_text())
    stimulus = realworld_source(config["source"])
    (geometry, _, geometry_metadata) = read_channel_geometry(Path(config["array"]["geometry"]), 16)
    rng = np.random.default_rng(config.get("seed", 0))
    scenes = {
        "random": lambda: random_scenes(rng, config, geometry),
        "open": lambda: open_scenes(rng, config, geometry),
    }[config["layout"]]()
    durations = {}
    (rooms, rows, materials, admittances) = ([], [], {}, {})
    custom = {}  # per-room calibrated materials
    for room_index, scene in enumerate(scenes):
        room_id = f"R{room_index:04d}"
        calibration = None
        if config["layout"] == "random" and "reverberation" in config:
            (scene, calibration) = calibrate_scene(rng, config, scene, room_id, custom)
        record = dict(
            room_id=room_id,
            room_m=[float(v) for v in scene["room_m"]],
            surface_materials=scene["surface_materials"],
            boxes=[asdict(box) for box in scene["boxes"]],
            open_surfaces=scene.get("open_surfaces", []),
            calibration=calibration,
            sources=[],
        )
        for source_index, (source, arrays) in enumerate(scene["sources"]):
            source_id = f"{room_id}-S{source_index:02d}"
            (cases, receivers) = ([], [])
            for array_index, ((center, yaw, microphones, pose, labels), fallback) in enumerate(
                arrays
            ):
                case_id = f"{source_id}-A{array_index:02d}"
                cases.append(
                    dict(
                        case_id=case_id,
                        array_center_m=center.tolist(),
                        array_yaw_deg=yaw,
                        pose=pose,
                        labels=labels,
                        quota_fallback=fallback,
                    )
                )
                receivers += [
                    dict(case_id=case_id, channel=c + 1, xyz_m=m.tolist())
                    for c, m in enumerate(microphones)
                ]
                rows.append(
                    dict(
                        case_id=case_id,
                        room_id=room_id,
                        source_id=source_id,
                        room_x_m=record["room_m"][0],
                        room_y_m=record["room_m"][1],
                        room_z_m=record["room_m"][2],
                        boxes=len(scene["boxes"]),
                        source_x_m=source[0],
                        source_y_m=source[1],
                        source_z_m=source[2],
                        array_x_m=center[0],
                        array_y_m=center[1],
                        array_z_m=center[2],
                        array_yaw_deg=yaw,
                        truth_local_azimuth_deg=pose["source_horizontal_azimuth_local_deg"],
                        source_distance_m=pose["source_distance_m"],
                        source_elevation_deg=pose["source_elevation_deg"],
                        quota_fallback=fallback,
                        **{k: v for k, v in labels.items() if k != "blocking_boxes"},
                    )
                )
            if not cases:
                continue
            record["sources"].append(
                dict(source_id=source_id, position_m=source.tolist(), cases=cases)
            )
            if "duration_s" in scene:
                durations[source_id] = scene["duration_s"]
            folder = args.output / "fdtd" / source_id
            folder.mkdir(parents=True, exist_ok=True)
            model = model_json(
                record["room_m"],
                scene["surface_materials"],
                scene["boxes"],
                [source],
                [r["xyz_m"] for r in receivers],
            )
            (folder / "model.json").write_text(json.dumps(model) + "\n")
            write_csv(
                folder / "receivers.csv",
                [
                    dict(
                        index=i,
                        case_id=r["case_id"],
                        channel=r["channel"],
                        x_m=r["xyz_m"][0],
                        y_m=r["xyz_m"][1],
                        z_m=r["xyz_m"][2],
                    )
                    for i, r in enumerate(receivers)
                ],
            )
            for name in model["mats_hash"]:
                if name in config.get("normal_admittance", {}):
                    admittances[name] = float(config["normal_admittance"][name])
                elif name in custom:
                    materials[name] = custom[name]
                elif name != RIGID:
                    materials.setdefault(name, absorption_of(name, config))
        rooms.append(record)
    if not rows:
        raise ValueError("no usable cases; widen the sampling ranges")
    args.output.mkdir(parents=True, exist_ok=True)
    write_csv(args.output / "cases.csv", rows)
    (args.output / "fdtd" / "materials.json").write_text(
        json.dumps(
            dict(
                octave_hz=OCTAVES_11_HZ,
                sabine_absorption=materials,
                normal_admittance=admittances,
            ),
            indent=2,
        )
        + "\n"
    )
    counts = {}
    for row in rows:
        counts[row["path_class"]] = counts.get(row["path_class"], 0) + 1
    manifest = dict(
        kind="rir_dataset_scenes",
        layout=config["layout"],
        config=config,
        stimulus=stimulus,
        array_geometry=geometry_metadata,
        cases=len(rows),
        rooms=len(rooms),
        class_counts=counts,
        excluded_classes=list(EXCLUDED),
        fdtd=config["fdtd"] | ({"durations_s": durations} if durations else {}),
        conventions=(
            "Room metres, +z up, floor z=0. Truth is the horizontal source azimuth from the array "
            "centre, local to array yaw (static, so equal at every frame centre). Path labels are "
            "computed at the array centre; edge routes are geometric, not amplitudes."
        ),
        rooms_detail=rooms,
    )
    (args.output / "scenes.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(
        json.dumps(
            dict(cases=len(rows), rooms=len(rooms), class_counts=counts, output=str(args.output)),
            indent=2,
        )
    )
