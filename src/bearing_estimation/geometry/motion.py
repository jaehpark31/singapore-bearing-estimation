"""World positions, yaw rotations and frame-centre local ground truth."""

from __future__ import annotations
import numpy as np
from .arrays import Geometry


def pose_at(condition: dict, t_s: float) -> tuple[np.ndarray, float, np.ndarray]:
    """Return world-frame receiver centre, yaw, and source point at time t."""
    ratio = np.clip(t_s / float(condition["duration_s"]), 0.0, 1.0)
    receiver = (1 - ratio) * np.asarray(
        condition["robot_start_m"], dtype=float
    ) + ratio * np.asarray(condition["robot_end_m"], dtype=float)
    source = (1 - ratio) * np.asarray(
        condition["source_start_m"], dtype=float
    ) + ratio * np.asarray(condition["source_end_m"], dtype=float)
    yaw = (1 - ratio) * float(condition["yaw_start_deg"]) + ratio * float(condition["yaw_end_deg"])
    return (receiver, yaw, source)


def local_truth(condition: dict, t_s: float) -> tuple[float, float, float, np.ndarray, np.ndarray]:
    (receiver, yaw, source) = pose_at(condition, t_s)
    delta = source - receiver
    world_azimuth = float(np.rad2deg(np.arctan2(delta[1], delta[0])) % 360)
    local_azimuth = (world_azimuth - yaw) % 360
    distance = float(np.linalg.norm(delta))
    return (local_azimuth, world_azimuth, distance, receiver, source)


def microphone_world_positions(geo: Geometry, centre: np.ndarray, yaw_deg: float) -> np.ndarray:
    yaw = np.deg2rad(yaw_deg)
    rotation = np.array(
        [[np.cos(yaw), -np.sin(yaw), 0.0], [np.sin(yaw), np.cos(yaw), 0.0], [0.0, 0.0, 1.0]]
    )
    return centre[None, :] + geo.xyz_m @ rotation.T
