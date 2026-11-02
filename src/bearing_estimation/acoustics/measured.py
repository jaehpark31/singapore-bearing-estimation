"""Room propagation from explicit measured array and source poses, without waveform scaling."""

import numpy as np
from scipy.signal import fftconvolve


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


def render_measured_room(
    geometry,
    source,
    sample_rate_hz,
    room_m,
    array_center_m,
    array_yaw_deg,
    source_position_m,
    absorption,
    max_order,
    speed_of_sound_m_s=343,
):
    """Return [samples, channels] and a pose record; retain complete convolution tails.

    The source PCM is used unchanged: no resampling, tiling, normalization or noise.
    Uniform absorption and ideal omnidirectional transducers are explicit assumptions.
    """
    source = np.asarray(source, dtype=float)
    if source.ndim != 1 or not len(source) or not np.isfinite(source).all() or not np.any(source):
        raise ValueError("source must be a finite, nonzero mono waveform")
    if (
        type(sample_rate_hz) is not int
        or sample_rate_hz <= 0
        or not np.isfinite(absorption)
        or not 0 <= absorption <= 1
        or type(max_order) is not int
        or max_order < 0
        or not np.isfinite(speed_of_sound_m_s)
        or speed_of_sound_m_s <= 0
    ):
        raise ValueError("invalid sample rate, absorption, reflection order or sound speed")
    microphones, pose = room_coordinates(
        geometry, room_m, array_center_m, array_yaw_deg, source_position_m
    )
    import pyroomacoustics as pra

    room = pra.ShoeBox(
        pose["room_dimensions_m"],
        fs=sample_rate_hz,
        materials=pra.Material(energy_absorption=float(absorption)),
        max_order=max_order,
        air_absorption=True,
        use_rand_ism=False,
    )
    room.c = float(speed_of_sound_m_s)
    room.add_microphone_array(microphones.T)
    room.add_source(pose["source_position_room_m"])
    room.compute_rir()
    signals = [
        fftconvolve(source, np.asarray(room.rir[channel][0]), mode="full")
        for channel in range(geometry.channels)
    ]
    audio = np.zeros((max(map(len, signals)), geometry.channels))
    for channel, signal in enumerate(signals):
        audio[: len(signal), channel] = signal
    pose.update(
        sample_rate_hz=sample_rate_hz,
        speed_of_sound_m_s=float(speed_of_sound_m_s),
        absorption_energy_uniform=float(absorption),
        max_reflection_order=max_order,
        source_samples=len(source),
        output_samples=len(audio),
        randomness="None; deterministic image source model, no randomized images or added noise",
        waveform_policy="Original mono PCM retained without resampling, peak normalization, tiling or cropping; full convolution tails kept",
        acoustic_assumptions="Shoebox walls, uniform energy absorption, air absorption, ideal omnidirectional source and microphones. No phone or microphone transfer-function model, no background noise.",
        timing_note="RIR propagation and fractional-delay filtering add global delay; align the simulated recording to the same canonical source before comparing frame times.",
    )
    return audio, pose
