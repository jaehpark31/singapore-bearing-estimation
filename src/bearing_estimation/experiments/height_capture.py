"""Analyze a retained height dataset using the unchanged PRA estimator and full source clock."""

import json
import os
from pathlib import Path
import shutil
import numpy as np
from bearing_estimation.evaluation.dataset_recording import align_source, estimate_dataset_band
from bearing_estimation.evaluation.height_capture import summarize_take, aggregate_heights
from bearing_estimation.io.files import sha256
from bearing_estimation.io.height_capture import load_height_dataset
from bearing_estimation.io.recordings import read_channel_geometry, read_recording
from bearing_estimation.io.tables import write_csv


def configure_parser(parser):
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)


def run(args):
    plan, dataset, measurement, verification = load_height_dataset(args.dataset)
    settings = plan["analysis"]
    source_path, geometry_path = Path(plan["source_wav"]), Path(plan["geometry_file"])
    reference, rate = read_recording(source_path)
    if reference.shape[1] != 1 or rate != 48000:
        raise ValueError("unchanged 48 kHz mono canonical source required")
    reference = reference[:, 0]
    geometry, columns, geo_metadata = read_channel_geometry(geometry_path, 16)
    if columns.tolist() != list(range(16)):
        raise ValueError("confirmed original 16-channel geometry required")
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "capture_plan_snapshot.json").write_text(json.dumps(plan, indent=2) + "\n")
    shutil.copy2(measurement, args.output / "measurements_snapshot.csv")
    summaries, inputs = [], []
    expected_times, expected_active, expected_grid = None, None, None
    for take in plan["takes"]:
        directory = Path(take["capture_directory"])
        wav, report_path = directory / "recording.wav", directory / "report.json"
        capture = json.loads(report_path.read_text())
        audio, actual_rate = read_recording(wav)
        if (
            actual_rate != rate
            or audio.shape != (capture["frames"], 16)
            or capture["sample_rate_hz"] != rate
            or capture["channels"] != 16
            or capture["capture_mode"] != "manual_external_playback"
            or capture["portaudio_status"]
            or np.any(np.abs(audio) >= 0.999)
        ):
            raise ValueError(f"capture format, mode or quality needs review: {take['take_id']}")
        input_record = dict(
            wav=str(wav), sha256=sha256(wav), capture_report_sha256=sha256(report_path)
        )
        inputs.append(input_record)
        alignment, evidence = align_source(
            audio, reference, rate, plan["source_content_interval_s"]
        )
        if not alignment["passes_heuristic"]:
            raise ValueError(f"source alignment needs review: {take['take_id']}")
        rows, scores, grid = estimate_dataset_band(
            audio,
            reference,
            rate,
            geometry,
            alignment,
            settings["band_hz"],
            window_ms=settings["frame_samples"] / rate * 1000,
            hop_ms=settings["hop_samples"] / rate * 1000,
            grid_deg=settings["grid_deg"],
        )
        times = np.array([r["source_center_s"] for r in rows])
        active = np.array([r["reference_active"] for r in rows])
        angles = np.array([r["estimated_deg"] for r in rows])
        if not np.array_equal(angles, grid[scores.argmax(axis=1)]):
            raise ValueError("CSV/map peak disagreement")
        if expected_times is None:
            expected_times, expected_active, expected_grid = times, active, grid
        elif not all(
            np.array_equal(a, b)
            for a, b in ((times, expected_times), (active, expected_active), (grid, expected_grid))
        ):
            raise ValueError("take source times, activity or grid differ")
        summary = summarize_take(rows, take, alignment)
        folder = args.output / "takes" / take["take_id"]
        folder.mkdir(parents=True)
        write_csv(folder / "frames.csv", rows)
        np.savez_compressed(folder / "maps.npz", scores=scores, grid_deg=grid)
        np.savez_compressed(folder / "alignment.npz", **evidence)
        (folder / "manifest.json").write_text(
            json.dumps(
                dict(
                    kind="height_capture_bearing",
                    take=take,
                    input=input_record,
                    alignment=alignment,
                    summary=summary,
                    truth_policy="No independent per-take measured xy; nominal deviations only.",
                ),
                indent=2,
            )
            + "\n"
        )
        summaries.append(summary)
        print(
            f"{take['take_id']}: mean={summary['active_circular_mean_deg']:.3f} deg, active={int(active.sum())}",
            flush=True,
        )
    heights = aggregate_heights(summaries, plan["takes"][0]["nominal_azimuth_deg"])
    write_csv(args.output / "take_summary.csv", summaries)
    write_csv(args.output / "height_summary.csv", heights)
    manifest = dict(
        kind="height_realworld_first_comparison",
        schema_version=1,
        dataset_root=str(args.dataset),
        dataset_id=dataset["dataset_id"],
        dataset_version=dataset["version"],
        dataset_manifest_sha256=sha256(args.dataset / "dataset.json"),
        capture_date_kst=dataset["collection_date_kst"],
        verification=verification,
        source_wav=str(source_path),
        source_sha256=sha256(source_path),
        source_content_interval_s=plan["source_content_interval_s"],
        geometry_file=str(geometry_path),
        geometry_sha256=sha256(geometry_path),
        geometry_evidence=geo_metadata["evidence_status"],
        settings=settings,
        speed_of_sound_m_s=343,
        seed=None,
        seed_note="Deterministic recorded analysis; no synthetic noise or frame sampling.",
        measured_array_plane_height_m=plan["measured_array_plane_height_m"],
        pose_policy=dataset["height_study"]["scope"],
        truth_policy="Nominal horizontal direction at every frame centre; not calibrated accuracy or elevation estimation.",
        normalization="No input normalization, mixing, denoising, gating or smoothing.",
        frame_count_per_take=len(expected_times),
        active_frames_per_take=int(expected_active.sum()),
        selected_source_frame_centres_s=expected_times.tolist(),
        source_active_mask=expected_active.tolist(),
        inputs=inputs,
        thread_limits={k: os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS")},
    )
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Saved {len(summaries)} takes: {args.output}")
