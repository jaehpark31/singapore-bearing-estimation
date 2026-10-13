"""Validated result views shared by plots and temporal analysis."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from bearing_estimation.evaluation.compare import canonical
from .tables import read_csv


def load_series(directory: Path, method=None, filters=None):
    directory = Path(directory)
    raw = read_csv(directory / "frames.csv")
    if not raw:
        raise ValueError("No frame records")
    rows = [canonical(r) for r in raw]
    metadata_path = directory / "manifest.json"
    metadata = json.loads(metadata_path.read_text()) if metadata_path.exists() else {}
    available = list(dict.fromkeys(r.get("method", "baseline") for r in rows))
    method = method or available[0]
    if method not in available:
        raise ValueError(f"Unknown method {method}; available {available}")
    selected = [(i, r) for i, r in enumerate(rows) if r.get("method", "baseline") == method]
    for key, value in (filters or {}).items():
        if value is not None:
            selected = [(i, r) for i, r in selected if r.get(key) == str(value)]
    if not selected:
        raise ValueError("No records match the plot selectors")
    # A temporal view contains one utterance, condition, array and noise realization.
    group_keys = [
        k
        for k in (
            "condition",
            "room_shape",
            "room",
            "pose",
            "snr_db",
            "requested_tir_db",
            "scene",
            "geometry",
            "speech_file",
            "speaker_id",
            "pair_id",
        )
        if k in selected[0][1]
    ]
    first = tuple(selected[0][1][k] for k in group_keys)
    selected = [(i, r) for i, r in selected if tuple(r[k] for k in group_keys) == first]
    indices = [i for i, _ in selected]
    selected_rows = [r for _, r in selected]
    original_rows = [raw[i] for i in indices]
    if "frame_samples" in metadata and "sample_rate_hz" in metadata:
        window = metadata["frame_samples"] / metadata["sample_rate_hz"]
    else:
        window = metadata.get("window_ms", metadata.get("frame_ms", 40)) / 1000

    def time(row):
        for key in ("time_s", "frame_center_s", "center_s"):
            if key in row:
                return float(row[key])
        return float(row["frame_start_s"]) + window / 2

    times = np.array([time(r) for r in selected_rows])
    if np.any(np.diff(times) <= 0):
        raise ValueError("Selected temporal records are not strictly time ordered")
    truth = np.array(
        [
            float(r.get("truth_deg", r.get("azimuth_deg", r.get("target_azimuth_deg"))))
            for r in selected_rows
        ]
    )
    predictions = np.array(
        [float(r.get("estimated_deg", r.get("mixed_estimate_deg"))) for r in selected_rows]
    )
    active = np.array(
        [
            str(r.get("active", r.get("oracle_target_active", "True"))).lower() in {"true", "1"}
            for r in selected_rows
        ]
    )
    grid, scores = None, None
    if (directory / "maps.npz").exists():
        with np.load(directory / "maps.npz", allow_pickle=False) as maps:
            grid = maps["grid_deg"].copy()
            if len(maps["scores"]) != len(raw):
                raise ValueError("Map rows are not aligned with CSV records")
            scores = maps["scores"][indices].copy()
    else:
        for name in ("srp_maps.npz", "pra_srp_maps.npz"):
            if (directory / name).exists():
                with np.load(directory / name, allow_pickle=False) as maps:
                    grid = maps["grid_deg"].copy()
                    key = method if method in maps else "scores"
                    if key not in maps:
                        raise ValueError("Requested method map is absent")
                    scores = maps[key].copy()
                break
    if scores is not None:
        if scores.shape != (len(times), len(grid)) or not np.isfinite(scores).all():
            raise ValueError("Nonfinite or mismatched SRP maps")
        if not np.allclose(grid[np.argmax(scores, axis=1)], predictions, atol=1e-10):
            raise ValueError("CSV peaks do not match the saved SRP map")
    return dict(
        directory=directory,
        method=method,
        rows=original_rows,
        metadata=metadata,
        time=times,
        truth=truth,
        prediction=predictions,
        active=active,
        error=np.abs((predictions - truth + 180) % 360 - 180),
        grid=grid,
        scores=scores,
        selection=dict(zip(group_keys, first)),
        window_s=window,
    )
