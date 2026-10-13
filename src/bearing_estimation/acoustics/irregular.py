"""Volume-matched box/L-room construction and paired RIR fields."""

from __future__ import annotations
import numpy as np
import pyroomacoustics as pra


def make_room(shape: str, fs: int, absorption: float, max_order: int):
    material = pra.Material(energy_absorption=absorption)
    if shape == "box":
        room = pra.ShoeBox(
            [6.0, 5.0, 3.0], fs=fs, materials=material, max_order=max_order, air_absorption=True
        )
        outline = [[0, 0], [6, 0], [6, 5], [0, 5]]
    elif shape == "L":
        outline = [[0, 0], [7, 0], [7, 3], [4, 3], [4, 5.25], [0, 5.25]]
        corners = np.array(outline, dtype=float).T
        room = pra.Room.from_corners(
            corners, fs=fs, materials=material, max_order=max_order, air_absorption=True
        )
        room.extrude(3.0, materials={"floor": material, "ceiling": material})
    else:
        raise ValueError(shape)
    room.c = 343.0
    return (room, outline)


def render_rirs(room, geometries, center: np.ndarray, source_xyz: np.ndarray):
    all_xyz = np.concatenate([center + g.xyz_m for g in geometries])
    if not room.is_inside(source_xyz) or not all((room.is_inside(p) for p in all_xyz)):
        raise ValueError("Source or microphones outside one room")
    room.add_source(source_xyz)
    room.add_microphone_array(all_xyz.T)
    room.compute_rir()
    rirs = {}
    cursor = 0
    for geo in geometries:
        rirs[geo.name] = [
            np.asarray(room.rir[i][0], dtype=float) for i in range(cursor, cursor + geo.channels)
        ]
        cursor += geo.channels
    return rirs
