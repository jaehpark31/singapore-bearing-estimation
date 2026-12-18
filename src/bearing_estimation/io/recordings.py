"""Read recorded audio without mixing channels, rescaling levels or assuming geometry."""

from pathlib import Path
import json
import numpy as np
import soundfile as sf
from bearing_estimation.geometry.arrays import Geometry


def read_recording(path: Path):
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"audio file does not exist: {path}")
    audio, rate = sf.read(path, dtype="float64", always_2d=True)
    if not audio.size or not np.isfinite(audio).all():
        raise ValueError(f"audio must be nonempty and finite: {path}")
    return audio, rate


def read_channel_geometry(path: Path, wav_channels: int, allow_provisional=False):
    """Coordinates and explicit 1-based WAV channel selection, without relabelling evidence."""
    metadata = json.loads(Path(path).read_text())
    required = {"name", "xyz_m", "usb_channels_one_based", "evidence", "evidence_status"}
    if required - metadata.keys():
        raise ValueError(f"geometry JSON missing {sorted(required - metadata.keys())}")
    status = metadata["evidence_status"]
    if status not in {"provisional", "confirmed"}:
        raise ValueError("geometry evidence_status must be provisional or confirmed")
    if status == "provisional" and not allow_provisional:
        raise ValueError(
            "Geometry is provisional; inspect its evidence and use --allow-provisional-geometry"
        )
    channels = metadata["usb_channels_one_based"]
    if (
        not isinstance(channels, list)
        or len(channels) < 2
        or any(type(i) is not int or not 1 <= i <= wav_channels for i in channels)
        or len(set(channels)) != len(channels)
    ):
        raise ValueError(
            "USB channels must be distinct 1-based integers within the WAV channel count"
        )
    if not isinstance(metadata["evidence"], str) or not metadata["evidence"].strip():
        raise ValueError("geometry evidence must describe its measurement or assumptions")
    geometry = Geometry(
        metadata["name"],
        np.asarray(metadata["xyz_m"], dtype=float),
        metadata["evidence"],
        metadata.get("description", "Explicit recording geometry"),
    )
    if geometry.channels != len(channels):
        raise ValueError(
            "one xyz_m coordinate is required per selected USB channel, in the same order"
        )
    return geometry, np.asarray(channels, dtype=int) - 1, metadata
