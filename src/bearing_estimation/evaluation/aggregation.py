"""Per-utterance dynamic aggregation; overlapping frames remain correlated."""

from __future__ import annotations
from collections import defaultdict
import numpy as np


def _summary(frames: list[dict]) -> list[dict]:
    groups: dict[tuple[str, str, str], list[dict]] = defaultdict(list)
    for row in frames:
        if row["oracle_speech_active"]:
            groups[row["condition"], row["speech_file"], row["geometry"]].append(row)
    result = []
    for (condition, speech_file, geometry), rows in sorted(groups.items()):
        errors = np.asarray([row["error_deg"] for row in rows], dtype=float)
        times = np.asarray([row["estimate_ms"] for row in rows], dtype=float)
        result.append(
            {
                "condition": condition,
                "scenario": rows[0]["scenario"],
                "speech_file": speech_file,
                "speaker_id": rows[0]["speaker_id"],
                "geometry": geometry,
                "n_active_correlated_frames": len(rows),
                "gt_elevation_min_deg": float(min((r["gt_elevation_deg"] for r in rows))),
                "gt_elevation_max_deg": float(max((r["gt_elevation_deg"] for r in rows))),
                "mae_deg": float(np.mean(errors)),
                "p50_deg": float(np.percentile(errors, 50)),
                "p90_deg": float(np.percentile(errors, 90)),
                "p95_deg": float(np.percentile(errors, 95)),
                "within_10deg": float(np.mean(errors <= 10)),
                "local_snr_p10_db": float(np.percentile([r["local_snr_db"] for r in rows], 10))
                if rows[0]["local_snr_db"] != ""
                else "",
                "local_snr_p50_db": float(np.percentile([r["local_snr_db"] for r in rows], 50))
                if rows[0]["local_snr_db"] != ""
                else "",
                "estimate_p95_ms": float(np.percentile(times, 95)),
                "mean_confidence_uncalibrated": float(np.mean([r["confidence"] for r in rows])),
            }
        )
    return result
