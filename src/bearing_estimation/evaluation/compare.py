"""Compare keyed numeric evidence; timings and host paths are never equality fields."""

from __future__ import annotations
import math
from pathlib import Path
from bearing_estimation.io.tables import read_csv

METHOD_NAMES = {"custom GCC–SRP": "baseline", "pyroomacoustics SRP": "pra"}
ALIASES = {
    "estimated_azimuth_deg": "estimated_deg",
    "estimate_deg": "estimated_deg",
    "pra_deg": "estimated_deg",
    "oracle_speech_active": "active",
    "estimated_local_azimuth_deg": "estimated_deg",
    "gt_robot_local_azimuth_deg": "truth_deg",
}


def canonical(row):
    result = {ALIASES.get(k, k): v for (k, v) in row.items()}
    if "method" in result:
        result["method"] = METHOD_NAMES.get(result["method"], result["method"])
    if "speech_file" in result:
        result["speech_file"] = Path(result["speech_file"]).name
    for key in ("snr_db", "frame_index", "time_s", "frame_start_s"):
        if key in result and result[key] != "":
            result[key] = format(float(result[key]), ".14g")
    return result


def compare_csv(
    expected: Path, actual: Path, keys=None, fields=None, atol=1e-10, allow_subset=False
):
    if not math.isfinite(atol) or atol < 0:
        raise ValueError("Comparison tolerance must be finite and nonnegative")
    before = [canonical(r) for r in read_csv(expected)]
    after = [canonical(r) for r in read_csv(actual)]
    if not before or not after:
        raise ValueError("Cannot compare empty results")
    common = set(before[0]) & set(after[0])
    if keys is None:
        candidates = (
            "case_id",
            "scene_id",
            "condition",
            "room_shape",
            "room",
            "pose",
            "scene",
            "pair_id",
            "tir_db",
            "snr_db",
            "speaker_id",
            "speech_file",
            "geometry",
            "method",
            "frame_index",
            "history_maps",
            "frame_start_s",
        )
        keys = [k for k in candidates if k in common]
    if not keys or not set(keys) <= common:
        raise ValueError(f"Invalid comparison keys: {keys}")
    fields = fields or [
        k for k in ("estimated_deg", "truth_deg", "error_deg", "confidence") if k in common
    ]
    if not fields or not set(fields) <= common:
        raise ValueError(f"Invalid comparison fields: {fields}")

    def index(rows):
        mapped = {}
        for row in rows:
            key = tuple((row[k] for k in keys))
            if key in mapped:
                raise ValueError(f"Duplicate comparison key: {key}; specify more --keys")
            mapped[key] = row
        return mapped

    (left, right) = (index(before), index(after))
    if not allow_subset and left.keys() != right.keys() or not right.keys() <= left.keys():
        raise ValueError(
            f"Record sets differ: expected {len(left)}, actual {len(right)}, unmatched actual {len(right.keys() - left.keys())}"
        )
    max_delta = {field: 0.0 for field in fields}
    for key, row in right.items():
        for field in fields:
            (a, b) = (left[key][field], row[field])
            # Inactive oracle-scored frames deliberately have no error value.
            if a == b == "":
                continue
            try:
                values = float(a), float(b)
                if not all(math.isfinite(v) for v in values):
                    raise ValueError(f"Nonfinite {field} at {key}")
                delta = abs(values[0] - values[1])
            except ValueError:
                raise ValueError(f"Different {field} at {key}: {a!r} vs {b!r}") from None
            if not math.isfinite(delta) or delta > atol:
                raise ValueError(f"Different {field} at {key}: {a} vs {b}; tolerance {atol}")
            max_delta[field] = max(max_delta[field], delta)
    return {
        "status": "passed",
        "compared_records": len(right),
        "keys": keys,
        "fields": fields,
        "atol": atol,
        "maximum_absolute_difference": max_delta,
        "expected_records": len(left),
        "subset": allow_subset,
    }
