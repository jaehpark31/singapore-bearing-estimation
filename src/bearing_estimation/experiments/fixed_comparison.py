"""Compare one explicitly linked fixed real take with simulations of its measured pose."""

import json
from pathlib import Path
import numpy as np
import soundfile as sf
from bearing_estimation.acoustics.measured import room_coordinates
from bearing_estimation.evaluation.fixed_recording import fixed_bearing_frames
from bearing_estimation.evaluation.recorded_signal import (
    signal_spectrum,
    relative_gcc_delays,
    background_diagnostics,
)
from bearing_estimation.io.files import sha256
from bearing_estimation.io.recordings import read_recording, read_channel_geometry
from bearing_estimation.io.tables import write_csv


def configure_parser(parser):
    parser.add_argument("--measurement-record", type=Path, required=True)
    parser.add_argument("--real-wav", type=Path, required=True)
    parser.add_argument("--background-wav", type=Path, required=True)
    parser.add_argument("--simulations", type=Path, nargs="+", required=True)
    parser.add_argument("--output", type=Path, required=True)


def run(args):
    measured = json.loads(args.measurement_record.read_text())
    for key, path in [("playback", args.real_wav), ("background", args.background_wav)]:
        linked = Path(measured["planned_captures"][key]["directory"]) / "recording.wav"
        if linked.resolve() != path.resolve():
            raise ValueError(
                "WAV must be explicitly linked to this measurement record; old unmeasured takes cannot be substituted"
            )
    reference_path = Path(measured["source"]["canonical_wav"])
    if sha256(reference_path) != measured["source"]["canonical_sha256"]:
        raise ValueError("canonical source hash disagrees with measurement record")
    reference, rate = read_recording(reference_path)
    if reference.shape[1] != 1:
        raise ValueError("canonical source must be mono")
    real, real_rate = read_recording(args.real_wav)
    background, bg_rate = read_recording(args.background_wav)
    if (
        rate != real_rate
        or rate != bg_rate
        or rate != 48000
        or real.shape[1] != 16
        or background.shape[1] != 16
    ):
        raise ValueError(
            "source, real and background must share 48 kHz and original 16-channel captures"
        )
    capture_reports = {}
    for name, wav, mode in [
        ("real", args.real_wav, "manual_external_playback"),
        ("background", args.background_wav, "background_only"),
    ]:
        capture = json.loads((wav.parent / "report.json").read_text())
        expected = real if name == "real" else background
        if (
            capture["capture_mode"] != mode
            or capture["frames"] != len(expected)
            or capture["sample_rate_hz"] != rate
            or capture["channels"] != 16
        ):
            raise ValueError("capture metadata disagrees with selected WAV or recording purpose")
        capture_reports[name] = capture
    geometry_path = Path(measured["geometry_file"])
    geometry, columns, geo_metadata = read_channel_geometry(geometry_path, 16)
    if columns.tolist() != list(range(16)):
        raise ValueError("comparison requires complete geometry in original USB order")
    microphones, pose = room_coordinates(
        geometry,
        measured["room"]["dimensions_m"],
        measured["array"]["center_room_xyz_m"],
        measured["array"]["front_direction_or_room_yaw_deg"],
        measured["playback"]["speaker_outlet_room_xyz_m"],
    )
    truth = pose["source_horizontal_azimuth_local_deg"]
    yaw = np.deg2rad(pose["array_yaw_deg"])
    rotation = np.array([[np.cos(yaw), -np.sin(yaw), 0], [np.sin(yaw), np.cos(yaw), 0], [0, 0, 1]])
    center = np.array(pose["array_center_room_m"])
    source = np.array(pose["source_position_room_m"])
    source_local = (source - center) @ rotation
    dims = pose["room_dimensions_m"]
    corners = np.array(
        [[x, y, z] for z in [0, dims[2]] for y in [0, dims[1]] for x in [0, dims[0]]]
    )
    room_local = (corners - center) @ rotation
    expected_delay = (
        (np.linalg.norm(microphones - source, axis=1) - np.linalg.norm(microphones[0] - source))
        / 343
        * rate
    )
    cases = [("real", "Real recording", args.real_wav, None)]
    for index, directory in enumerate(args.simulations, start=1):
        manifest = json.loads((directory / "manifest.json").read_text())
        if (
            manifest["kind"] != "measured_pose_simulation"
            or manifest["source_sha256"] != sha256(reference_path)
            or manifest["geometry_sha256"] != sha256(geometry_path)
        ):
            raise ValueError("simulation must use the same canonical source and confirmed geometry")
        if manifest["pose"]["speed_of_sound_m_s"] != 343:
            raise ValueError("simulation sound speed must match the 343 m/s PRA comparison setting")
        for key in [
            "room_dimensions_m",
            "array_center_room_m",
            "source_position_room_m",
            "array_yaw_deg",
        ]:
            if not np.allclose(manifest["pose"][key], pose[key], rtol=0, atol=1e-9):
                raise ValueError("simulation pose disagrees with measured take")
        wav = directory / "recording.wav"
        if sha256(wav) != manifest["recording_sha256"]:
            raise ValueError("simulated WAV hash disagrees with its manifest")
        label = (
            "Direct-path simulation"
            if manifest["pose"]["max_reflection_order"] == 0
            else f"Assumed room simulation {index}"
        )
        cases.append((f"sim{index:02d}", label, wav, manifest))
    args.output.mkdir(parents=True, exist_ok=True)
    bg_summary, bg_trace = background_diagnostics(background, rate)
    f, bg_psd = signal_spectrum(background, rate)
    _, ref_psd = signal_spectrum(
        reference[
            round(measured["source"]["content_interval_s"][0] * rate) : round(
                measured["source"]["content_interval_s"][1] * rate
            )
        ],
        rate,
    )
    results = []
    for key, label, wav, simulation in cases:
        audio, fs = read_recording(wav)
        if fs != rate or audio.shape[1] != geometry.channels:
            raise ValueError("simulation sample rate/channel count disagrees")
        rows, scores, grid, summary, analysis, alignment = fixed_bearing_frames(
            audio,
            rate,
            reference[:, 0],
            measured["source"]["content_interval_s"],
            geometry,
            truth,
            background if key == "real" else None,
        )
        folder = args.output / key
        folder.mkdir()
        write_csv(folder / "frames.csv", rows)
        np.savez_compressed(folder / "maps.npz", scores=scores, grid_deg=grid)
        np.savez_compressed(folder / "alignment.npz", **alignment)
        a, b = [round(value * rate) for value in analysis["interval_s"]]
        clip = audio[a:b]
        channel = int(np.argmax(np.mean(clip**2, axis=0)))
        peak = float(np.max(np.abs(clip[:, channel])))
        gain = 0.8 / peak if peak else 1.0
        sf.write(folder / "preview_mono.wav", clip[:, channel] * gain, rate, subtype="PCM_16")
        _, psd = signal_spectrum(clip, rate)
        delays = relative_gcc_delays(audio, rate, geometry, rows, analysis["frame_samples"])
        np.savez_compressed(
            folder / "signal.npz",
            frequencies_hz=f,
            psd=psd,
            relative_delay_samples=delays,
            expected_relative_delay_samples=expected_delay,
        )
        scene = dict(
            coordinates="Array local metres; +x front, +y left, +z up; mic plane z=0",
            measured_bearing_deg=truth,
            approximate_distance_m=pose["source_distance_m"],
            source_position_local_m=source_local.tolist(),
            room_corners_local_m=room_local.tolist(),
            room_dimensions_m=dims,
            pose=pose,
            source_label="iPhone 16" if key == "real" else "Ideal simulated source",
            placement_description=f"Reported fixed front pose, {truth:g} deg, {pose['source_distance_m']:g} m",
            placement_evidence=measured["reported_fixed_truth"]["basis"],
            uncertainty=measured["reported_fixed_truth"]["uncertainty"],
            use="Fixed measured-pose pilot comparison; one take, not calibration or general accuracy benchmark",
        )
        manifest = dict(
            kind="fixed_bearing",
            schema_version=1,
            label=label,
            source_recording=str(wav),
            source_recording_sha256=sha256(wav),
            geometry=geo_metadata,
            geometry_file=str(geometry_path),
            geometry_sha256=sha256(geometry_path),
            analysis=analysis,
            summary=summary,
            scene=scene,
            preview=dict(
                file="preview_mono.wav",
                usb_channel_one_based=channel + 1,
                gain=gain,
                duration_s=len(clip) / rate,
                note="Normalized listening preview only; original numerical inputs unchanged",
            ),
            measurement_record=str(args.measurement_record),
            measurement_record_sha256=sha256(args.measurement_record),
            canonical_source_sha256=sha256(reference_path),
            simulation=simulation,
        )
        (folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        results.append(
            dict(
                key=key,
                label=label,
                summary=summary,
                rows=rows,
                scores=scores,
                grid=grid,
                analysis=analysis,
                alignment=alignment,
                psd=psd,
                delays=delays,
            )
        )
        print(label, json.dumps(summary), flush=True)
    summary = dict(
        kind="fixed_pose_comparison",
        measurement_record=str(args.measurement_record),
        measurement_record_sha256=sha256(args.measurement_record),
        pose=pose,
        canonical_source=str(reference_path),
        canonical_source_sha256=sha256(reference_path),
        real_recording_sha256=sha256(args.real_wav),
        background_recording_sha256=sha256(args.background_wav),
        capture_quality={
            key: dict(
                portaudio_status=value["portaudio_status"],
                max_clipped_fraction=max(value["clipped_fraction"]),
            )
            for key, value in capture_reports.items()
        },
        cases={item["key"]: item["summary"] for item in results},
        background=bg_summary,
        uncertainty=measured["reported_fixed_truth"]["uncertainty"],
        scope="Single fixed-pose pilot. Geometry and processing are shared; speaker/mic response, background and room acoustics are not fully matched. Real uncertainty unquantified. No causal attribution to individual acoustic factors. Earlier unmeasured handheld takes excluded.",
        gcc_note="Mean per-frame PHAT cross-spectrum, absolute correlation peak, 8x interpolation, spacing-limited lag search, reference USB1. Source position used only for the separate expected delay, not peak selection.",
    )
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    write_csv(
        args.output / "metrics.csv",
        [dict(case=item["key"], label=item["label"], **item["summary"]) for item in results],
    )
    write_csv(
        args.output / "relative_delays.csv",
        [
            dict(
                usb_channel_one_based=i + 1,
                expected_samples=float(expected_delay[i]),
                **{item["key"] + "_samples": float(item["delays"][i]) for item in results},
            )
            for i in range(geometry.channels)
        ],
    )
    np.savez_compressed(
        args.output / "spectra_and_background.npz",
        frequencies_hz=f,
        reference_psd=ref_psd,
        background_psd=bg_psd,
        **bg_trace,
    )
    from bearing_estimation.visualization.fixed_comparison import plot_comparison

    plot_comparison(
        results,
        reference,
        rate,
        f,
        ref_psd,
        bg_psd,
        bg_trace,
        expected_delay,
        truth,
        args.output / "comparison.png",
    )
    print("Saved comparison:", args.output, flush=True)
