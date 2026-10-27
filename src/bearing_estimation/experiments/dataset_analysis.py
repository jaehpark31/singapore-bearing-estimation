"""Analyze a verified recording dataset with common settings and explicit pose evidence."""

import json
from datetime import datetime
from pathlib import Path
import numpy as np
import soundfile as sf

from bearing_estimation.acoustics.measured import render_measured_room
from bearing_estimation.evaluation.dataset_recording import (
    align_source,
    estimate_dataset_band,
    summarize_bearings,
)
from bearing_estimation.evaluation.recorded_signal import signal_spectrum, relative_gcc_delays
from bearing_estimation.io.files import sha256
from bearing_estimation.io.recorded_dataset import contained, verify_recorded_dataset
from bearing_estimation.io.recordings import read_recording, read_channel_geometry
from bearing_estimation.io.tables import write_csv
from bearing_estimation.io.analysis_layout import NAMES as F, band_folder

BANDS = {"broadband": (300, 4000), "low": (300, 1000), "mid": (1000, 2000), "high": (2000, 4000)}


def configure_parser(parser):
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--conditions", nargs="+")
    parser.add_argument("--include-simulations", action="store_true")
    parser.add_argument(
        "--band-hz",
        type=float,
        nargs=2,
        metavar=("LOW_HZ", "HIGH_HZ"),
        help="Analyze only this band; default analyzes 300-4000, 300-1000, 1000-2000 and 2000-4000 Hz",
    )
    parser.add_argument(
        "--compare-analysis-run",
        type=Path,
        help="Saved run for side-by-side score maps on identical input frames and activity masks",
    )
    parser.add_argument(
        "--purpose",
        default="Compare horizontal bearing behavior across recorded placement, distance and obstacle conditions.",
        help="Research question recorded in the summary and analysis manifest",
    )
    parser.add_argument("--output", type=Path, required=True)


def _scene(condition, geometry, room_m):
    center = np.asarray(condition["array_center_room_m"])
    yaw = np.deg2rad(condition["array_yaw_deg"])
    rotation = np.array([[np.cos(yaw), -np.sin(yaw), 0], [np.sin(yaw), np.cos(yaw), 0], [0, 0, 1]])
    source = np.asarray(condition["source_room_m"])
    corners = np.array(
        [[x, y, z] for z in [0, room_m[2]] for y in [0, room_m[1]] for x in [0, room_m[0]]]
    )
    obstacle = condition["obstacle"]
    polygon = None
    if obstacle:
        x, half = obstacle["distance_from_array_m"], obstacle["width_m"] / 2
        floor, top = -center[2], obstacle["height_m"] - center[2]
        polygon = [[x, -half, floor], [x, half, floor], [x, half, top], [x, -half, top]]
    return dict(
        measured_bearing_deg=condition["measured_truth_deg"],
        approximate_distance_m=condition["distance_m"],
        source_position_local_m=((source - center) @ rotation).tolist(),
        room_corners_local_m=((corners - center) @ rotation).tolist(),
        placement_description=condition["label"],
        placement_evidence=condition["pose_evidence"],
        uncertainty="User-reported placement; uncertainty unquantified; corner room coordinates derived",
        source_label="iPhone 16",
        obstacle=obstacle,
        obstacle_polygon_local_m=polygon,
        coordinates="Local metres; +x array front, +y left, +z up; microphone plane z=0",
    )


def _analyze_case(audio, reference, rate, geometry, scene, output, bands, metadata):
    alignment, evidence = align_source(audio, reference, rate, metadata["reference_interval_s"])
    output.mkdir(parents=True)
    np.savez_compressed(output / F["alignment_evidence"], **evidence)
    (output / F["alignment"]).write_text(json.dumps(alignment, indent=2) + "\n")
    summaries = []
    primary = next(iter(bands))
    for name, band in bands.items():
        rows, scores, grid = estimate_dataset_band(
            audio, reference, rate, geometry, alignment, band
        )
        summary = summarize_bearings(
            rows, alignment["passes_heuristic"], scene["measured_bearing_deg"]
        )
        summary.update(
            case_id=metadata["case_id"],
            band=name,
            band_low_hz=band[0],
            band_high_hz=band[1],
            alignment_pearson=alignment["pearson"],
        )
        summaries.append(summary)
        folder = output / band_folder(band)
        folder.mkdir()
        write_csv(folder / F["frames"], rows)
        np.savez_compressed(folder / F["scores"], grid_deg=grid, scores=scores)
        (folder / F["band_summary"]).write_text(json.dumps(summary, indent=2) + "\n")
        if name == primary:
            clip = audio[alignment["first"] : alignment["last"]]
            channel = int(np.argmax(np.mean(clip**2, axis=0)))
            peak = float(np.max(np.abs(clip[:, channel])))
            gain = 0.8 / peak if peak else 1
            sf.write(folder / F["preview"], clip[:, channel] * gain, rate, subtype="PCM_16")
            f, psd = signal_spectrum(clip, rate)
            observed = relative_gcc_delays(audio, rate, geometry, rows, round(0.04 * rate))
            # Expected direct-path delays are a separate diagnostic, never used for peak selection.
            source_local = np.asarray(scene["source_position_local_m"])
            distances = np.linalg.norm(geometry.xyz_m - source_local, axis=1)
            expected = (distances - distances[0]) / 343 * rate
            np.savez_compressed(
                output / F["signal"],
                frequencies_hz=f,
                psd=psd,
                observed_relative_delay_samples=observed,
                nominal_direct_delay_samples=expected,
            )
            analysis = dict(
                method="pra",
                sample_rate_hz=rate,
                frame_samples=round(0.04 * rate),
                hop_samples=round(0.02 * rate),
                grid_deg=2,
                band_hz=list(band),
                speed_of_sound_m_s=343,
                interval_s=[alignment["first"] / rate, alignment["last"] / rate],
                reference_interval_s=metadata["reference_interval_s"],
                reference_activity_db_below_peak=20,
                activity_band_hz=[300, 4000],
                temporal_average_maps=1,
                energy_gate_db=None,
                background_band_power=None,
                frame_time="window centre",
                window="Hann",
                mode="far",
                source_count=1,
                alignment_pearson=alignment["pearson"],
                alignment_note="10 ms envelope candidate; r>=0.65 is a review heuristic, not confidence",
                output_dimension="horizontal azimuth only",
            )
            manifest = dict(
                kind="dataset_bearing",
                schema_version=1,
                label=metadata["label"],
                source_recording=metadata["source_recording"],
                source_recording_sha256=metadata["source_recording_sha256"],
                source_recording_base=metadata.get("source_recording_base", "project_root"),
                dataset_root=metadata.get("dataset_root"),
                geometry=metadata["geometry"],
                analysis=analysis,
                summary=summary,
                scene=scene,
                dataset_id=metadata["dataset_id"],
                preview=dict(
                    file=F["preview"],
                    duration_s=len(clip) / rate,
                    gain=gain,
                    usb_channel_one_based=channel + 1,
                ),
                simulation=metadata.get("simulation"),
            )
            (folder / F["metadata"]).write_text(json.dumps(manifest, indent=2) + "\n")
    return summaries, alignment


def run(args):
    verification = verify_recorded_dataset(args.dataset)
    dataset = json.loads((args.dataset / "dataset.json").read_text())
    conditions = dataset["conditions"]
    if args.conditions:
        unknown = set(args.conditions) - {c["id"] for c in conditions}
        if unknown:
            raise ValueError(f"unknown dataset condition IDs: {sorted(unknown)}")
        conditions = [c for c in conditions if c["id"] in args.conditions]
    reference_path = contained(args.dataset, dataset["stimulus"]["wav"])
    reference, rate = read_recording(reference_path)
    if reference.shape[1] != 1:
        raise ValueError("canonical source must be mono")
    reference = reference[:, 0]
    bands = {"selected": tuple(args.band_hz)} if args.band_hz else BANDS
    if any(not 0 < low < high < rate / 2 for low, high in bands.values()):
        raise ValueError("band limits must satisfy 0 < LOW_HZ < HIGH_HZ < Nyquist")
    comparison = None
    if args.compare_analysis_run:
        previous = args.compare_analysis_run / F["summary"]
        previous_summary = json.loads(previous.read_text())
        if previous_summary["dataset_manifest_sha256"] != sha256(args.dataset / "dataset.json"):
            raise ValueError("score-map comparison requires the identical dataset manifest")
        comparison = dict(
            analysis_run=str(args.compare_analysis_run),
            summary_sha256=sha256(previous),
        )
    geometry, columns, geo = read_channel_geometry(contained(args.dataset, dataset["geometry"]), 16)
    if columns.tolist() != list(range(16)):
        raise ValueError("dataset analysis requires original complete 16-channel USB order")
    args.output.mkdir(parents=True, exist_ok=True)
    metrics, inspections, simulation_metrics, model_keys = [], [], [], {}
    for condition in conditions:
        path = contained(args.dataset, condition["wav"])
        audio, actual_rate = read_recording(path)
        capture = json.loads(contained(args.dataset, condition["capture_report"]).read_text())
        if (
            actual_rate != rate
            or actual_rate != 48000
            or audio.shape[1] != 16
            or len(audio) != capture["frames"]
            or capture["sample_rate_hz"] != rate
            or capture["channels"] != 16
            or capture["capture_mode"] != "manual_external_playback"
        ):
            raise ValueError(f"capture/source format mismatch for {condition['id']}")
        scene = _scene(condition, geometry, dataset["room_dimensions_m"])
        metadata = dict(
            case_id=condition["id"],
            label=condition["label"],
            source_recording=condition["wav"],
            source_recording_base="dataset_root",
            dataset_root=str(args.dataset),
            source_recording_sha256=sha256(path),
            geometry=geo,
            dataset_id=dataset["dataset_id"],
            reference_interval_s=dataset["stimulus"]["content_interval_s"],
        )
        summaries, alignment = _analyze_case(
            audio,
            reference,
            rate,
            geometry,
            scene,
            args.output / F["conditions"] / condition["id"],
            bands,
            metadata,
        )
        metrics.extend(summaries)
        clip = audio[alignment["first"] : alignment["last"]]
        inspections.append(
            dict(
                condition_id=condition["id"],
                alignment_pearson=alignment["pearson"],
                aligned_start_s=alignment["first"] / rate,
                aligned_end_s=alignment["last"] / rate,
                alignment_passes_heuristic=alignment["passes_heuristic"],
                source_file_origin_s=alignment["first"] / rate
                - metadata["reference_interval_s"][0],
                peak_abs=float(np.max(np.abs(audio))),
                clipped_fraction=float(np.max(np.mean(np.abs(audio) >= 0.999, axis=0))),
                all_channels_nonzero=bool(np.all(np.max(np.abs(audio), axis=0) > 0)),
                min_channel_playback_rms_dbfs=float(
                    np.min(20 * np.log10(np.maximum(np.sqrt(np.mean(clip**2, axis=0)), 1e-12)))
                ),
                max_channel_playback_rms_dbfs=float(
                    np.max(20 * np.log10(np.maximum(np.sqrt(np.mean(clip**2, axis=0)), 1e-12)))
                ),
                portaudio_status=capture["portaudio_status"],
                background_status=condition["background_status"],
            )
        )
        print(condition["id"], json.dumps(summaries[0]), flush=True)
        if not args.include_simulations:
            continue
        center, yaw, source = (
            condition[k] for k in ("array_center_room_m", "array_yaw_deg", "source_room_m")
        )
        key = f"{condition['array_location']}_d{condition['distance_m']:g}m"
        if key in model_keys:
            continue
        model_keys[key] = []
        for model, absorption, order in [("direct", 1.0, 0), ("assumed_room", 0.4, 8)]:
            case_id = key + "_" + model
            simulated, pose = render_measured_room(
                geometry,
                reference,
                rate,
                dataset["room_dimensions_m"],
                center,
                yaw,
                source,
                absorption,
                order,
            )
            folder = args.output / F["simulations"] / case_id
            folder.mkdir(parents=True)
            sf.write(
                folder / "ideal_unobstructed_16ch_48khz_float.wav", simulated, rate, subtype="FLOAT"
            )
            # Analyze the exact serialized simulation used as numerical evidence.
            simulated, _ = read_recording(folder / "ideal_unobstructed_16ch_48khz_float.wav")
            simulation = dict(
                pose=pose,
                obstacle_modeled=False,
                note="Unobstructed ideal reference; acrylic scattering/diffraction is NOT modeled",
            )
            model_metadata = dict(
                metadata,
                case_id=case_id,
                label=case_id,
                source_recording=str(
                    (folder / "ideal_unobstructed_16ch_48khz_float.wav").relative_to(args.output)
                ),
                source_recording_base="analysis_root",
                source_recording_sha256=sha256(folder / "ideal_unobstructed_16ch_48khz_float.wav"),
                simulation=simulation,
            )
            model_scene = dict(
                scene,
                obstacle=None,
                obstacle_polygon_local_m=None,
                source_label="Ideal unobstructed source",
            )
            rows, _ = _analyze_case(
                simulated,
                reference,
                rate,
                geometry,
                model_scene,
                folder / "srp_phat_analysis",
                {next(iter(bands)): next(iter(bands.values()))},
                model_metadata,
            )
            simulation_metrics.extend(rows)
            model_keys[key].append(case_id)
            print("Reference model:", case_id, flush=True)
    write_csv(args.output / F["metrics"], metrics)
    write_csv(args.output / F["acquisition"], inspections)
    if simulation_metrics:
        write_csv(args.output / F["simulation_metrics"], simulation_metrics)
    summary = dict(
        analysis_date=datetime.now().astimezone().date().isoformat(),
        analysis_task="srp-phat-frequency-band-comparison"
        if args.band_hz
        else "srp-phat-distance-obstacle-comparison",
        analysis_purpose=args.purpose,
        dataset_id=dataset["dataset_id"],
        dataset_version=dataset["version"],
        dataset_root=str(args.dataset),
        dataset_manifest_sha256=sha256(args.dataset / "dataset.json"),
        verification=verification,
        condition_ids=[c["id"] for c in conditions],
        bands_hz=bands,
        score_map_comparison=comparison,
        model_references=model_keys,
        settings="PRA far-field, 40 ms Hann, 20 ms hop, 2 deg, c=343 m/s; no smoothing",
        scope="One take per condition, shared source-active frames across bands. Central truth user-reported; corner accuracy null, nominal deviations only. No new background recordings. Simulations are ideal UNOBSTRUCTED references, not acrylic obstacle models or matched RT60/transducer/noise.",
        metrics=metrics,
        acquisition=inspections,
        simulation_metrics=simulation_metrics,
    )
    (args.output / F["summary"]).write_text(json.dumps(summary, indent=2) + "\n")
    from bearing_estimation.visualization.dataset_analysis import plot_dataset, write_dataset_replay

    plot_dataset(args.output, conditions, dataset)
    write_dataset_replay(args.output, conditions)
    print("Saved dataset analysis:", args.output, flush=True)
