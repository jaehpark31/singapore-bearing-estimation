"""Quasi-static emission-time RIR snapshots with partition-of-unity overlap-add; no Doppler."""

from __future__ import annotations
import numpy as np
import pyroomacoustics as pra
from scipy.signal import fftconvolve
from bearing_estimation.geometry.arrays import Geometry
from bearing_estimation.geometry.motion import pose_at, microphone_world_positions


def rir_at(
    condition: dict, geos: list[Geometry], sample_rate_hz: int, t_s: float
) -> dict[str, list[np.ndarray]]:
    """Compute one 3D shoebox RIR snapshot for all arrays in a shared scene."""
    dimensions = np.asarray(condition["room_m"], dtype=float)
    (centre, yaw, source) = pose_at(condition, t_s)
    microphone_groups: list[np.ndarray] = []
    slices: dict[str, slice] = {}
    cursor = 0
    for geo in geos:
        xyz = microphone_world_positions(geo, centre, yaw)
        if not np.all((xyz > 0.05) & (xyz < dimensions - 0.05)):
            raise ValueError(f"{condition['name']} {geo.name}: microphones outside room")
        slices[geo.name] = slice(cursor, cursor + geo.channels)
        cursor += geo.channels
        microphone_groups.append(xyz)
    room = pra.ShoeBox(
        dimensions.tolist(),
        fs=sample_rate_hz,
        max_order=int(condition["max_order"]),
        materials=pra.Material(energy_absorption=float(condition["absorption"])),
        air_absorption=True,
    )
    room.c = 343.0
    room.add_source(source)
    room.add_microphone_array(np.concatenate(microphone_groups).T)
    room.compute_rir()
    return {
        geo.name: [
            np.asarray(room.rir[index][0], dtype=np.float64)
            for index in range(slices[geo.name].start, slices[geo.name].stop)
        ]
        for geo in geos
    }


def snapshot_knots(samples: int, sample_rate_hz: int, update_ms: float) -> np.ndarray:
    hop = max(1, round(sample_rate_hz * update_ms / 1000))
    knots = np.arange(0, samples, hop, dtype=int)
    if knots[-1] != samples - 1:
        knots = np.r_[knots, samples - 1]
    return knots


def partition_weights(knots: np.ndarray, index: int, samples: int) -> tuple[int, np.ndarray]:
    """Triangular input weights; all snapshots sum to one at each source sample."""
    centre = int(knots[index])
    left = int(knots[index - 1]) if index else 0
    right = int(knots[index + 1]) if index + 1 < len(knots) else samples - 1
    start = 0 if index == 0 else left + 1
    stop = samples if index + 1 == len(knots) else right
    positions = np.arange(start, stop, dtype=int)
    weights = np.ones(len(positions), dtype=np.float64)
    if index:
        rising = positions < centre
        weights[rising] = (positions[rising] - left) / (centre - left)
    if index + 1 < len(knots):
        falling = positions > centre
        weights[falling] = (right - positions[falling]) / (right - centre)
    return (start, weights)


def render_weighted_rirs(
    dry: np.ndarray,
    knots: np.ndarray,
    snapshots: list[dict[str, list[np.ndarray]]],
    geos: list[Geometry],
) -> dict[str, np.ndarray]:
    """Overlap-add h_k * (w_k x), preserving one continuous dry waveform."""
    if len(snapshots) != len(knots):
        raise ValueError("one RIR snapshot is required per knot")
    maximum_rir = max(
        (len(rir) for snapshot in snapshots for group in snapshot.values() for rir in group)
    )
    output = {
        geo.name: np.zeros((geo.channels, len(dry) + maximum_rir - 1), dtype=np.float64)
        for geo in geos
    }
    for index, snapshot in enumerate(snapshots):
        (start, weight) = partition_weights(knots, index, len(dry))
        weighted = dry[start : start + len(weight)] * weight
        for geo in geos:
            for microphone, rir in enumerate(snapshot[geo.name]):
                convolved = fftconvolve(weighted, rir, mode="full")
                output[geo.name][microphone, start : start + len(convolved)] += convolved
    return output
