"""Shared 3D shoebox acoustic field for paired microphone-array experiments."""

from __future__ import annotations
from time import perf_counter
import numpy as np
from scipy.signal import fftconvolve
from bearing_estimation.geometry.arrays import Geometry


def source_direction(azimuth_deg: float, elevation_deg: float) -> np.ndarray:
    (a, e) = np.deg2rad((azimuth_deg, elevation_deg))
    return np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])


def build_shared_shoebox_rirs(
    geometries: list[Geometry],
    room_m: tuple[float, float, float],
    absorption: float,
    max_order: int,
    azimuth_deg: float,
    elevation_deg: float,
    distance_m: float,
    array_height_m: float,
    sample_rate_hz: int,
) -> tuple[dict[str, list[np.ndarray]], float]:
    """Build microphone RIRs in one room for reuse across speech/noise cases.

    ``absorption`` is a uniform energy absorption coefficient in the image
    source model. Real board frequency response, casing, robot structure,
    diffraction, and moving-source acoustics are not represented.
    """
    try:
        import pyroomacoustics as pra
    except ImportError as exc:
        raise RuntimeError("pyroomacoustics is required; install requirements.txt") from exc
    dims = np.asarray(room_m, dtype=float)
    if dims.shape != (3,) or np.any(dims <= 0):
        raise ValueError("room_m must be three positive dimensions")
    if not 0 <= absorption <= 1 or max_order < 0:
        raise ValueError("absorption must be in [0,1] and max_order nonnegative")
    if distance_m <= 0 or not 0 < array_height_m < dims[2]:
        raise ValueError("invalid source distance or array height")
    center = np.array([dims[0] / 2, dims[1] / 2, array_height_m])
    source = center + distance_m * source_direction(azimuth_deg, elevation_deg)
    if not np.all((source > 0.05) & (source < dims - 0.05)):
        raise ValueError(f"source {source.tolist()} lies outside room interior {dims.tolist()}")
    slices: dict[str, slice] = {}
    groups = []
    cursor = 0
    for geo in geometries:
        if geo.name in slices:
            raise ValueError(f"duplicate geometry: {geo.name}")
        xyz = center + geo.xyz_m
        if not np.all((xyz > 0) & (xyz < dims)):
            raise ValueError(f"{geo.name} microphones lie outside the room")
        groups.append(xyz)
        slices[geo.name] = slice(cursor, cursor + geo.channels)
        cursor += geo.channels
    microphones = np.concatenate(groups).T
    t0 = perf_counter()
    room = pra.ShoeBox(
        dims.tolist(),
        fs=sample_rate_hz,
        max_order=max_order,
        materials=pra.Material(energy_absorption=absorption),
        air_absorption=True,
    )
    room.c = 343.0
    room.add_source(source)
    room.add_microphone_array(microphones)
    room.compute_rir()
    rir_ms = (perf_counter() - t0) * 1000
    rirs = {}
    for geo in geometries:
        rirs[geo.name] = [
            np.asarray(room.rir[mic][0], dtype=np.float64)
            for mic in range(slices[geo.name].start, slices[geo.name].stop)
        ]
    return (rirs, rir_ms)


def convolve_shared_rirs(
    geometries: list[Geometry], speech: np.ndarray, rirs: dict[str, list[np.ndarray]]
) -> dict[str, np.ndarray]:
    rendered = {}
    for geo in geometries:
        rendered[geo.name] = np.asarray(
            [fftconvolve(speech, rir, mode="full")[: len(speech)] for rir in rirs[geo.name]]
        )
    return rendered


def render_shared_shoebox(
    geometries: list[Geometry],
    speech: np.ndarray,
    room_m: tuple[float, float, float],
    absorption: float,
    max_order: int,
    azimuth_deg: float,
    elevation_deg: float,
    distance_m: float,
    array_height_m: float,
    sample_rate_hz: int,
) -> tuple[dict[str, np.ndarray], float]:
    """Convenience wrapper for one-off rendering."""
    (rirs, rir_ms) = build_shared_shoebox_rirs(
        geometries,
        room_m,
        absorption,
        max_order,
        azimuth_deg,
        elevation_deg,
        distance_m,
        array_height_m,
        sample_rate_hz,
    )
    return (convolve_shared_rirs(geometries, speech, rirs), rir_ms)
