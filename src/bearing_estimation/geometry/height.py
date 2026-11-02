"""Static vertical sweeps at fixed horizontal range and local azimuth."""

from itertools import product
import numpy as np
from bearing_estimation.acoustics.measured import room_coordinates


def height_poses(config, geometry):
    poses = []
    for scene in config["scenes"]:
        center = np.asarray(scene["array_center_m"], dtype=float)
        for distance, azimuth, height in product(
            scene["horizontal_distances_m"], scene["azimuths_deg"], config["height_offsets_m"]
        ):
            if not np.isfinite([distance, azimuth, height]).all() or distance <= 0:
                raise ValueError(
                    "finite heights/azimuths and positive horizontal distances required"
                )
            angle = np.deg2rad(azimuth + scene["array_yaw_deg"])
            source = center + [distance * np.cos(angle), distance * np.sin(angle), height]
            _, pose = room_coordinates(
                geometry, scene["room_m"], center, scene["array_yaw_deg"], source
            )
            poses.append(
                dict(
                    pose_id=f"p{len(poses):04d}",
                    scene=scene["name"],
                    horizontal_distance_m=float(distance),
                    azimuth_deg=float(azimuth % 360),
                    height_offset_m=float(height),
                    elevation_deg=pose["source_elevation_deg"],
                    slant_distance_m=pose["source_distance_m"],
                    room_pose=pose,
                )
            )
    keys = [
        (p["scene"], p["horizontal_distance_m"], p["azimuth_deg"], p["height_offset_m"])
        for p in poses
    ]
    if not keys or len(set(keys)) != len(keys):
        raise ValueError("height study must contain distinct poses")
    return poses
