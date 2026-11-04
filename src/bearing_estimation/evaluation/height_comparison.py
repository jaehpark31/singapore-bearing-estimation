"""Comparable height statistics on a shared source clock, including inactive gaps."""

import numpy as np
from bearing_estimation.evaluation.dataset_recording import summarize_bearings


def series_summary(case, nominal_deg, hop_s):
    """Count jumps only across consecutive active source frames, never across gaps."""
    rows = [
        dict(estimated_deg=float(row["estimated_deg"]), reference_active=bool(active))
        for row, active in zip(case["rows"], case["active"])
    ]
    base = summarize_bearings(rows, True, None, nominal_deg)
    angles = np.array([float(row["estimated_deg"]) for row in case["rows"]])
    pairs = (
        case["active"][:-1]
        & case["active"][1:]
        & np.isclose(np.diff(case["times"]), hop_s, rtol=0, atol=1e-9)
    )
    changes = np.abs((np.diff(angles) + 180) % 360 - 180)
    return dict(
        mean_deg=base["active_circular_mean_deg"],
        std_deg=base["active_circular_std_deg"],
        nominal_deviation_mae_deg=base["nominal_deviation_mae_deg"],
        active_frames=int(case["active"].sum()),
        adjacent_active_pairs=int(pairs.sum()),
        jumps_over_15deg=int(np.sum(pairs & (changes > 15))),
    )
