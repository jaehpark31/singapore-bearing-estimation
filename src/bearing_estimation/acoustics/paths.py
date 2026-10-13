"""Visibility-checked geometric paths; no ray amplitude or high-order coverage."""

from __future__ import annotations
import numpy as np
import pyroomacoustics as pra


def make_room(sc, sample_rate_hz=48000):
    mat = pra.Material(energy_absorption=sc["absorption"])
    room = pra.Room.from_corners(
        np.asarray(sc["outline"], dtype=float).T,
        fs=sample_rate_hz,
        materials=mat,
        max_order=sc["max_order"],
        air_absorption=True,
    )
    room.extrude(sc["height"], materials={"floor": mat, "ceiling": mat})
    room.c = 343.0
    return room


def visible_segment(room, a, b):
    return all((room.is_inside((1 - q) * a + q * b) for q in np.linspace(0.01, 0.99, 35)))


def plane_ray(room, mic, source, axis, value):
    image = source.copy()
    image[axis] = 2 * value - source[axis]
    denominator = image[axis] - mic[axis]
    if abs(denominator) < 1e-09:
        return None
    ratio = (value - mic[axis]) / denominator
    if not 0 < ratio < 1:
        return None
    hit = mic + ratio * (image - mic)
    if visible_segment(room, mic, hit) and visible_segment(room, hit, source):
        return hit
    return None


def wall_ray(room, mic, source, a, b, height):
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    edge = b - a
    unit = edge / np.linalg.norm(edge)
    normal = np.array([-unit[1], unit[0]])
    signed = float(np.dot(source[:2] - a, normal))
    image = source.copy()
    image[:2] -= 2 * signed * normal
    denom = float(np.dot(image[:2] - mic[:2], normal))
    if abs(denom) < 1e-09:
        return None
    ratio = float(-np.dot(mic[:2] - a, normal) / denom)
    if not 0 < ratio < 1:
        return None
    hit = mic + ratio * (image - mic)
    projection = float(np.dot(hit[:2] - a, edge) / np.dot(edge, edge))
    if not 0.005 < projection < 0.995 or not 0 < hit[2] < height:
        return None
    if visible_segment(room, mic, hit) and visible_segment(room, hit, source):
        return hit
    return None
