"""Explicit JSON trajectory models for the archived room-scene suite."""

from __future__ import annotations

import numpy as np

from .motion import microphone_world_positions


def point_at(path: dict, time_s: float) -> np.ndarray:
    kind = path["kind"]
    if kind == "constant":
        return np.array(path["point_m"], dtype=float)
    if kind == "waypoints":
        points = np.asarray(path["points_m"], dtype=float)
        return np.array([np.interp(time_s, path["times_s"], points[:, j]) for j in range(3)])
    if kind in {"linear", "linear_sine"}:
        position = np.array(path["start_m"], dtype=float) + time_s * np.array(path["velocity_m_s"])
        if kind == "linear_sine":
            position[path["axis"]] += path["amplitude_m"] * np.sin(
                2 * np.pi * time_s / path["period_s"]
            )
        return position
    if kind == "orbit":
        phase = (
            path["initial_phase_pi"] * np.pi + path["sweep_pi"] * np.pi * time_s / path["period_s"]
        )
        center = path["center_m"]
        return np.array(
            [
                center[0] + path["radii_m"][0] * np.cos(phase),
                center[1] + path["radii_m"][1] * np.sin(phase),
                center[2] + path["height_amplitude_m"] * np.sin(np.pi * time_s / path["period_s"]),
            ]
        )
    raise ValueError(f"Unknown trajectory kind: {kind}")


def yaw_at(path, time_s):
    if path["kind"] == "constant":
        return float(path["degrees"])
    if path["kind"] == "sinusoidal":
        return float(path["amplitude_deg"] * np.sin(2 * np.pi * time_s / path["period_s"]))
    raise ValueError("Unknown yaw model")


def positions(scene, time_s, geometry):
    center = point_at(scene["center"], time_s)
    source = point_at(scene["source"], time_s)
    yaw = yaw_at(scene["yaw"], time_s)
    return center, source, yaw, microphone_world_positions(geometry, center, yaw)


def local_bearing(center, source, yaw):
    delta = source - center
    return float((np.rad2deg(np.arctan2(delta[1], delta[0])) - yaw) % 360)
