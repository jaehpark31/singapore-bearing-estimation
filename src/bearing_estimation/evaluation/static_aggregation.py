"""Static utterance and condition summaries, preserving the original estimands."""

from __future__ import annotations
from collections import defaultdict
from pathlib import Path
import numpy as np
from bearing_estimation.geometry.arrays import Geometry


def _percentile(values: list[float], q: float) -> float:
    return float(np.percentile(values, q)) if values else float("nan")


def _summarize(frames: list[dict], geometries: list[Geometry]) -> tuple[list[dict], list[dict]]:
    groups = defaultdict(list)
    paired_groups = defaultdict(dict)
    for row in frames:
        if not row["oracle_speech_active"]:
            continue
        groups[row["condition"], row["geometry"]].append(row)
        paired_groups[row["case_id"], row["frame_index"]][row["geometry"]] = row
    summary = []
    for (condition, geometry), rows in sorted(groups.items()):
        errors = [float(r["error_deg"]) for r in rows]
        times = [float(r["estimate_ms"]) for r in rows]
        summary.append(
            {
                "condition": condition,
                "geometry": geometry,
                "n_speech_files": len(set((r["speech_file"] for r in rows))),
                "n_speakers": len(set((r["speaker_id"] for r in rows))),
                "n_active_frames_correlated": len(rows),
                "mae_deg": float(np.mean(errors)),
                "p50_deg": _percentile(errors, 50),
                "p90_deg": _percentile(errors, 90),
                "p95_deg": _percentile(errors, 95),
                "within_5deg": float(np.mean(np.asarray(errors) <= 5)),
                "within_10deg": float(np.mean(np.asarray(errors) <= 10)),
                "estimate_p50_ms": _percentile(times, 50),
                "estimate_p90_ms": _percentile(times, 90),
                "estimate_p95_ms": _percentile(times, 95),
            }
        )
    utterances = defaultdict(lambda: defaultdict(list))
    for rows in paired_groups.values():
        base = rows.get("uma16_v2_42mm_grid")
        if base is None:
            continue
        for geo in geometries[1:]:
            contender = rows.get(geo.name)
            if contender is None:
                continue
            key = (base["condition"], base["speech_file"], geo.name)
            utterances[key]["base"].append(float(base["error_deg"]))
            utterances[key]["proxy"].append(float(contender["error_deg"]))
    paired = []
    for (condition, speech_file, geometry), values in sorted(utterances.items()):
        paired.append(
            {
                "condition": condition,
                "speaker_id": Path(speech_file).parent.name,
                "speech_file": speech_file,
                "geometry": geometry,
                "n_aligned_active_frames": len(values["base"]),
                "uma16_utterance_mae_deg": float(np.mean(values["base"])),
                "proxy_utterance_mae_deg": float(np.mean(values["proxy"])),
                "proxy_minus_uma16_mae_deg": float(
                    np.mean(values["proxy"]) - np.mean(values["base"])
                ),
            }
        )
    return (summary, paired)
