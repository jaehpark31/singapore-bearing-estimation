"""Validation for the historical B1/B2 condition schema."""

from __future__ import annotations
import json
from pathlib import Path
import numpy as np


def _vec3(values: object, label: str) -> np.ndarray:
    result = np.asarray(values, dtype=float)
    if result.shape != (3,) or not np.isfinite(result).all():
        raise ValueError(f"{label} must be three finite metre coordinates")
    return result


def validate_conditions(path: Path) -> list[dict]:
    conditions = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(conditions, list) or not conditions:
        raise ValueError("dynamic conditions must be a nonempty JSON list")
    names: set[str] = set()
    for condition in conditions:
        required = {
            "name",
            "scenario",
            "room_m",
            "absorption",
            "max_order",
            "duration_s",
            "rir_update_ms",
            "robot_start_m",
            "robot_end_m",
            "yaw_start_deg",
            "yaw_end_deg",
            "source_start_m",
            "source_end_m",
            "noise_type",
            "snr_db",
        }
        missing = required - condition.keys()
        if missing:
            raise ValueError(f"{condition.get('name', '?')} missing {sorted(missing)}")
        name = str(condition["name"])
        if name in names:
            raise ValueError(f"duplicate condition name {name}")
        names.add(name)
        scenario = condition["scenario"]
        if scenario not in {"B1_moving_cart_moving_speech", "B2_static_Go1_moving_speech"}:
            raise ValueError(f"unsupported scenario {scenario}")
        dims = _vec3(condition["room_m"], "room_m")
        if np.any(dims <= 0) or not 0 <= float(condition["absorption"]) <= 1:
            raise ValueError(f"invalid room or absorption for {name}")
        if int(condition["max_order"]) < 0 or float(condition["duration_s"]) <= 0:
            raise ValueError(f"invalid order or duration for {name}")
        if not 20 <= float(condition["rir_update_ms"]) <= 500:
            raise ValueError(f"rir_update_ms must be 20..500 for {name}")
        for key in ("robot_start_m", "robot_end_m", "source_start_m", "source_end_m"):
            point = _vec3(condition[key], key)
            if not np.all((point > 0.1) & (point < dims - 0.1)):
                raise ValueError(f"{name}: {key} is outside the room interior")
        if scenario.startswith("B2") and (
            not np.allclose(condition["robot_start_m"], condition["robot_end_m"])
            or float(condition["yaw_start_deg"]) != float(condition["yaw_end_deg"])
        ):
            raise ValueError(f"{name}: B2 robot pose must be stationary")
        if np.allclose(condition["source_start_m"], condition["source_end_m"]):
            raise ValueError(f"{name}: source must move")
        if condition["noise_type"] not in {"none", "white", "pink", "tonal", "impulsive"}:
            raise ValueError(f"{name}: unsupported noise type")
        if condition["noise_type"] != "none" and condition["snr_db"] is None:
            raise ValueError(f"{name}: snr_db is required for added noise")
    return conditions
