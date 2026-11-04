"""Load retained height captures without relying on historical outputs paths."""

import json
from pathlib import Path
import numpy as np
from bearing_estimation.io.files import sha256
from bearing_estimation.io.recorded_dataset import contained, verify_recorded_dataset


def load_height_dataset(root):
    root = Path(root)
    verification = verify_recorded_dataset(root)
    metadata = json.loads((root / "dataset.json").read_text())
    study = metadata["height_study"]
    settings = study["analysis"]
    if (
        settings["method"] != "pra"
        or settings["temporal_smoothing"]
        or metadata["acquisition"]["sample_rate_hz"] != 48000
        or metadata["acquisition"]["channels"] != 16
    ):
        raise ValueError("height capture analysis requires unsmoothed PRA and 48 kHz/16 channels")
    source = contained(root, metadata["stimulus"]["wav"])
    geometry = contained(root, metadata["geometry"])
    measurement = contained(root, study["measurement_file"])
    takes = []
    for condition in sorted(metadata["conditions"], key=lambda c: c["sequence"]):
        wav = contained(root, condition["wav"])
        report = contained(root, condition["capture_report"])
        if report.parent != wav.parent or wav.name != "recording.wav":
            raise ValueError("capture WAV and report must share their take directory")
        takes.append(
            dict(
                take_id=condition["id"],
                sequence=condition["sequence"],
                repeat=condition["repeat"],
                height_offset_m=condition["height_offset_m"],
                horizontal_distance_m=condition["horizontal_distance_m"],
                nominal_azimuth_deg=condition["nominal_azimuth_deg"],
                planned_source_local_x_m=condition["planned_source_local_xyz_m"][0],
                planned_source_local_y_m=condition["planned_source_local_xyz_m"][1],
                planned_source_local_z_m=condition["planned_source_local_xyz_m"][2],
                capture_directory=str(wav.parent),
            )
        )
    if not takes:
        raise ValueError("height dataset has no takes")
    pairs = [(t["repeat"], t["height_offset_m"]) for t in takes]
    heights = sorted({h for _, h in pairs})
    repeats = sorted({r for r, _ in pairs})
    if 0 not in heights or sorted(pairs) != [(r, h) for r in repeats for h in heights]:
        raise ValueError("each repeat must have exactly one take at every height including zero")
    distances = [t["horizontal_distance_m"] for t in takes]
    angles = [t["nominal_azimuth_deg"] for t in takes]
    if (
        not np.isfinite(distances + angles + heights).all()
        or min(distances) <= 0
        or len(set(distances)) != 1
        or len(set(angles)) != 1
    ):
        raise ValueError("height capture requires fixed finite positive range and nominal azimuth")
    plan = dict(
        kind="height_capture_plan",
        schema_version=1,
        status="retained_captured",
        site_id=metadata["site_id"],
        dataset_id=metadata["dataset_id"],
        source_wav=str(source),
        source_sha256=sha256(source),
        source_content_interval_s=metadata["stimulus"]["content_interval_s"],
        geometry_file=str(geometry),
        geometry_sha256=sha256(geometry),
        planned_room_dimensions_m=metadata["room_dimensions_m"],
        planned_array_center_room_m=study["planned_array_center_room_m"],
        planned_array_yaw_deg=study["planned_array_yaw_deg"],
        measured_array_plane_height_m=study["measured_array_plane_height_m"],
        actual_playback_volume=study["actual_playback_volume"],
        actual_phone_orientation=study["actual_phone_orientation"],
        analysis=settings,
        takes=takes,
    )
    return plan, metadata, measurement, verification
