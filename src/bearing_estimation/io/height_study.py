"""Validated height-study configuration and saved frame/map evidence."""

import json
import re
from pathlib import Path
import numpy as np
from bearing_estimation.io.tables import read_csv


def read_height_config(path):
    config = json.loads(Path(path).read_text())
    if (
        config["sample_rate_hz"] != 48000
        or config["frame_samples"] != 1920
        or config["hop_samples"] != 960
        or config["band_hz"] != [300, 4000]
    ):
        raise ValueError("height study retains 48 kHz, 40/20 ms and 300-4000 Hz")
    return config


def validate_height_config(config):
    heights = config["height_offsets_m"]
    seeds = config["noise_seeds"]
    grid = config["grid_deg"]
    count = config["active_frames_per_case"]
    if type(count) is not int or count < 0:
        raise ValueError(
            "active_frames_per_case must be a nonnegative integer; 0 selects all active frames"
        )
    if not heights or 0 not in heights or not np.isfinite(heights).all():
        raise ValueError("finite height offsets including a zero-height baseline required")
    if (
        not seeds
        or any(type(s) is not int or s < 0 for s in seeds)
        or len(set(seeds)) != len(seeds)
    ):
        raise ValueError("distinct nonnegative integer noise seeds required")
    if not np.isfinite(grid) or not 0 < grid < 360 or not np.isclose(360 / grid % 1, 0):
        raise ValueError("grid_deg must divide 360")
    for key in ("scenes", "models"):
        names = [r["name"] for r in config[key]]
        if (
            not names
            or len(set(names)) != len(names)
            or any(not re.fullmatch(r"[A-Za-z0-9_-]+", n) for n in names)
        ):
            raise ValueError(f"distinct {key} names required")
    for model in config["models"]:
        if (
            type(model["max_order"]) is not int
            or model["max_order"] < 0
            or not 0 <= model["absorption"] <= 1
            or (model["snr_db"] is not None and not np.isfinite(model["snr_db"]))
        ):
            raise ValueError("invalid reflection or SNR model")


def load_height_case(directory):
    directory = Path(directory)
    metadata = json.loads((directory / "manifest.json").read_text())
    rows = read_csv(directory / "frames.csv")
    with np.load(directory / "maps.npz", allow_pickle=False) as saved:
        grid, scores = saved["grid_deg"].copy(), saved["scores"].copy()
    angles = np.array([float(r["estimated_deg"]) for r in rows])
    times = np.array([float(r["source_center_s"]) for r in rows])
    flags = [r["reference_active"].lower() for r in rows]
    if (
        not len(rows)
        or grid.ndim != 1
        or len(grid) < 2
        or not np.isfinite(grid).all()
        or np.any(np.diff(grid) <= 0)
        or scores.shape != (len(rows), len(grid))
        or not np.isfinite(scores).all()
        or not np.isfinite(times).all()
        or np.any(np.diff(times) <= 0)
        or any(f not in {"true", "false"} for f in flags)
        or not np.allclose(grid[np.argmax(scores, axis=1)], angles, rtol=0, atol=1e-9)
    ):
        raise ValueError("height-study frame/map evidence is inconsistent")
    return dict(
        metadata=metadata,
        rows=rows,
        grid=grid,
        scores=scores,
        times=times,
        active=np.array([f == "true" for f in flags]),
    )


def load_height_summary(root):
    from .files import sha256

    root = Path(root)
    identity = json.loads((root / "run.json").read_text())
    for name in ("summary.csv", "manifest.json"):
        if sha256(root / name) != identity["artifacts_sha256"][name]:
            raise ValueError(f"height run checksum mismatch: {name}")
    manifest = json.loads((root / "manifest.json").read_text())
    rows = read_csv(root / "summary.csv")
    if manifest["kind"] != "source_height_sensitivity" or len(rows) != manifest["case_count"]:
        raise ValueError("invalid height run or incomplete summaries")
    if len({r["case_id"] for r in rows}) != len(rows):
        raise ValueError("duplicate height case summaries")
    return manifest, rows
