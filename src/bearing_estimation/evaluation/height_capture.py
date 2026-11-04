"""Take-level and equal-take height summaries, without pooling independent repeats."""

import numpy as np
from bearing_estimation.evaluation.dataset_recording import summarize_bearings


def signed_difference(a, b):
    return float((a - b + 180) % 360 - 180)


def summarize_take(rows, take, alignment):
    angles = np.array([r["estimated_deg"] for r in rows])
    active = np.array([r["reference_active"] for r in rows])
    pairs = active[:-1] & active[1:]
    changes = np.abs((np.diff(angles) + 180) % 360 - 180)
    summary = dict(
        take_id=take["take_id"],
        sequence=take["sequence"],
        repeat=take["repeat"],
        planned_height_offset_m=take["height_offset_m"],
        planned_horizontal_distance_m=take["horizontal_distance_m"],
        alignment_pearson=alignment["pearson"],
        **summarize_bearings(rows, True, None, take["nominal_azimuth_deg"]),
    )
    summary.update(
        adjacent_active_pairs=int(pairs.sum()),
        adjacent_jump_over_15deg_count=int(np.sum((changes > 15) & pairs)),
        active_mean_offset_from_nominal_deg=signed_difference(
            summary["active_circular_mean_deg"], take["nominal_azimuth_deg"]
        ),
    )
    return summary


def aggregate_heights(summaries, nominal_deg):
    baselines = {r["repeat"]: r for r in summaries if r["planned_height_offset_m"] == 0}
    for row in summaries:
        baseline = baselines[row["repeat"]]
        row.update(
            zero_height_baseline_take_id=baseline["take_id"],
            delta_mean_direction_deg=signed_difference(
                row["active_circular_mean_deg"], baseline["active_circular_mean_deg"]
            ),
            delta_circular_std_deg=row["active_circular_std_deg"]
            - baseline["active_circular_std_deg"],
        )
    result = []
    for height in sorted({r["planned_height_offset_m"] for r in summaries}):
        selected = [r for r in summaries if r["planned_height_offset_m"] == height]
        means = np.array([r["active_circular_mean_deg"] for r in selected])
        offsets = (means - nominal_deg + 180) % 360 - 180
        deltas = [r["delta_mean_direction_deg"] for r in selected]
        result.append(
            dict(
                planned_height_offset_m=height,
                independent_takes=len(selected),
                equal_take_weight_mean_direction_deg=float(
                    np.rad2deg(np.angle(np.exp(1j * np.deg2rad(means)).mean())) % 360
                ),
                take_mean_offset_min_deg=float(offsets.min()),
                take_mean_offset_max_deg=float(offsets.max()),
                delta_mean_direction_min_deg=min(deltas),
                delta_mean_direction_max_deg=max(deltas),
                mean_within_take_circular_std_deg=float(
                    np.mean([r["active_circular_std_deg"] for r in selected])
                ),
                adjacent_jump_over_15deg_count=sum(
                    r["adjacent_jump_over_15deg_count"] for r in selected
                ),
            )
        )
    return result
