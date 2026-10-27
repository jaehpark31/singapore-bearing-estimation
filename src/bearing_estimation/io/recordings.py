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


def load_recorded_bearings(directory: Path):
    """Validate CSV, score maps, frame times and local scene data before replay."""
    from .tables import read_csv

    directory = Path(directory)
    from .analysis_layout import NAMES

    study_format = (directory / NAMES["metadata"]).is_file()
    names = (
        NAMES
        if study_format
        else dict(
            metadata="manifest.json",
            frames="frames.csv",
            scores="maps.npz",
            preview="preview_mono.wav",
        )
    )
    paths = {key: directory / names[key] for key in ("metadata", "frames", "scores", "preview")}
    manifest = json.loads(paths["metadata"].read_text())
    fixed = manifest.get("kind") == "fixed_bearing"
    dataset = manifest.get("kind") == "dataset_bearing"
    if manifest.get("kind") not in {"recorded_bearing", "fixed_bearing", "dataset_bearing"}:
        raise ValueError("replay requires a recorded_bearing or fixed_bearing result directory")
    rows = read_csv(paths["frames"])
    if not rows:
        raise ValueError("recorded bearing run has no frames")
    with np.load(paths["scores"], allow_pickle=False) as data:
        grid, scores = data["grid_deg"].copy(), data["scores"].copy()
    times = np.array([float(row["frame_center_s"]) for row in rows])
    angles = np.array([float(row["estimated_deg"]) for row in rows])
    power_available = all(row.get("band_power_contrast_db") not in {"", None} for row in rows)
    if not fixed and not dataset and not power_available:
        raise ValueError("qualitative recorded replay requires saved band contrasts")
    powers = (
        np.array([float(row["band_power_contrast_db"]) for row in rows])
        if power_available
        else np.zeros(len(rows))
    )
    if (
        scores.shape != (len(rows), len(grid))
        or not np.isfinite(scores).all()
        or not np.isfinite(grid).all()
        or not np.isfinite(times).all()
        or not np.isfinite(angles).all()
        or not np.isfinite(powers).all()
        or np.any(np.diff(times) <= 0)
        or not np.allclose(grid[np.argmax(scores, axis=1)], angles)
    ):
        raise ValueError("recorded frame times, estimates or score maps are inconsistent")
    interval = manifest["analysis"]["interval_s"]
    if times[0] < interval[0] or times[-1] > interval[1]:
        raise ValueError("frame centres lie outside the saved analysis interval")
    flags = [row["reference_active" if fixed or dataset else "energy_gate"].lower() for row in rows]
    if any(flag not in {"true", "false"} for flag in flags):
        raise ValueError("display mask flags must be true or false")
    if fixed:
        truth = manifest["scene"]["measured_bearing_deg"]
        if truth is None or not np.isfinite(truth) or not 0 <= truth < 360:
            raise ValueError("fixed replay requires finite measured bearing truth")
        saved_truth = np.array([float(row["truth_deg"]) for row in rows])
        if not np.allclose(saved_truth, truth, rtol=0, atol=1e-9):
            raise ValueError("saved frame truth disagrees with measured scene")
        if manifest["geometry"]["evidence_status"] != "confirmed":
            raise ValueError("fixed replay requires confirmed channel geometry")
    if dataset:
        if manifest["geometry"]["evidence_status"] != "confirmed":
            raise ValueError("dataset replay requires confirmed channel geometry")
        truth = manifest["scene"].get("measured_bearing_deg")
        if truth is not None and (not np.isfinite(truth) or not 0 <= truth < 360):
            raise ValueError("dataset truth must be null or a finite azimuth")
    return dict(
        directory=directory,
        paths=paths,
        manifest=manifest,
        rows=rows,
        grid=grid,
        scores=scores,
        time_s=times,
        estimated_deg=angles,
        band_power_contrast_db=powers,
        power_available=power_available,
        display_mask="reference_activity" if fixed or dataset else "energy_gate",
        energy_gate=np.array([flag == "true" for flag in flags]),
    )
