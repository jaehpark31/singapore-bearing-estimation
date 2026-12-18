"""Room propagation from explicit measured array and source poses, without waveform scaling."""

import numpy as np


def room_coordinates(geometry, room_m, array_center_m, array_yaw_deg, source_position_m):
    """Rotate centered array coordinates into a right-handed room frame (metres)."""
    dimensions, center, source = [
        np.asarray(value, dtype=float) for value in (room_m, array_center_m, source_position_m)
    ]
    if any(
        value.shape != (3,) or not np.isfinite(value).all()
        for value in (dimensions, center, source)
    ):
        raise ValueError("room, array center and source must be finite xyz vectors in metres")
    if np.any(dimensions <= 0) or not np.isfinite(array_yaw_deg):
        raise ValueError("room dimensions must be positive and array yaw finite")
    yaw = np.deg2rad(array_yaw_deg)
    rotation = np.array([[np.cos(yaw), -np.sin(yaw), 0], [np.sin(yaw), np.cos(yaw), 0], [0, 0, 1]])
    microphones = geometry.xyz_m @ rotation.T + center
    if not np.all((microphones > 0) & (microphones < dimensions)):
        raise ValueError("every microphone must lie strictly inside the measured room")
    if not np.all((source > 0) & (source < dimensions)):
        raise ValueError("source must lie strictly inside the measured room")
    displacement = source - center
    horizontal_distance = float(np.linalg.norm(displacement[:2]))
    if horizontal_distance <= 1e-9:
        raise ValueError("horizontal azimuth is undefined directly above or below the array center")
    azimuth = float(
        (np.rad2deg(np.arctan2(displacement[1], displacement[0])) - array_yaw_deg) % 360
    )
    if azimuth >= 360:
        azimuth = 0.0
    return microphones, dict(
        room_dimensions_m=dimensions.tolist(),
        array_center_room_m=center.tolist(),
        array_yaw_deg=float(array_yaw_deg % 360),
        source_position_room_m=source.tolist(),
        microphones_room_m=microphones.tolist(),
        source_distance_m=float(np.linalg.norm(displacement)),
        source_horizontal_distance_m=horizontal_distance,
        source_horizontal_azimuth_local_deg=azimuth,
        source_elevation_deg=float(np.rad2deg(np.arctan2(displacement[2], horizontal_distance))),
        coordinate_convention="Room xyz right-handed; +z up. Array yaw counterclockwise from room +x; array local +x front, +y left.",
    )
