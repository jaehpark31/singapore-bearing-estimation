"""Reproduce the first nine height captures using the installed package, without plotting.

Run from the repository root; output must be a new directory under outputs/.
"""

import argparse
import json
import os
from pathlib import Path
import shutil

import numpy as np

from bearing_estimation.evaluation.dataset_recording import (
    align_source,
    estimate_dataset_band,
    summarize_bearings,
)
from bearing_estimation.io.files import sha256
from bearing_estimation.io.provenance import capture_identity, finalize_run
from bearing_estimation.io.recordings import read_channel_geometry, read_recording
from bearing_estimation.io.tables import write_csv


def signed_difference(a, b):
    return float((a - b + 180) % 360 - 180)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--session', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    root = Path.cwd().resolve()
    if not (root / 'pyproject.toml').is_file():
        raise ValueError('Run from the repository root')
    if not args.output.resolve().is_relative_to(root / 'outputs'):
        raise ValueError('Use a new output under outputs/')
    identity = capture_identity(root)
    plan_path = args.session / 'capture_plan.json'
    plan = json.loads(plan_path.read_text())
    settings = plan['analysis']
    assert settings['method'] == 'pra' and not settings['temporal_smoothing']
    source_path, geometry_path = Path(plan['source_wav']), Path(plan['geometry_file'])
    assert sha256(source_path) == plan['source_sha256']
    assert sha256(geometry_path) == plan['geometry_sha256']
    reference, rate = read_recording(source_path)
    assert reference.shape[1] == 1 and rate == 48000
    reference = reference[:, 0]
    geometry, columns, geo_metadata = read_channel_geometry(geometry_path, 16)
    assert columns.tolist() == list(range(16))
    takes = plan['takes']
    assert len(takes) == 9
    assert sorted((t['repeat'], t['height_offset_m']) for t in takes) == [
        (repeat, height) for repeat in (1, 2, 3) for height in (0, 0.5, 1)
    ]
    inputs = []
    for take in takes:
        directory = Path(take['capture_directory'])
        wav = directory / 'recording.wav'
        quality = json.loads((args.session / 'quality' / take['take_id'] / 'report.json').read_text())
        assert sha256(wav) == quality['recording_sha256']
        capture = json.loads((directory / 'report.json').read_text())
        assert not capture['portaudio_status']
        inputs.append(dict(wav=str(wav), sha256=sha256(wav), capture_report_sha256=sha256(directory / 'report.json')))
    args.output.mkdir(parents=True, exist_ok=False)
    shutil.copy2(plan_path, args.output / 'capture_plan_snapshot.json')
    shutil.copy2(args.session / 'measurements.csv', args.output / 'measurements_snapshot.csv')
    shutil.copy2(__file__, args.output / 'analyze.py')
    summaries = []
    expected_times, expected_active, expected_grid = None, None, None
    for take, input_record in zip(takes, inputs):
        wav = Path(input_record['wav'])
        audio, actual_rate = read_recording(wav)
        assert actual_rate == rate and audio.shape == (720000, 16)
        assert np.isfinite(audio).all() and not np.any(np.abs(audio) >= 0.999)
        alignment, evidence = align_source(audio, reference, rate, plan['source_content_interval_s'])
        assert alignment['passes_heuristic']
        rows, scores, grid = estimate_dataset_band(
            audio, reference, rate, geometry, alignment, settings['band_hz'],
            window_ms=settings['frame_samples'] / rate * 1000,
            hop_ms=settings['hop_samples'] / rate * 1000,
            grid_deg=settings['grid_deg'],
        )
        angles = np.array([row['estimated_deg'] for row in rows])
        active = np.array([row['reference_active'] for row in rows])
        times = np.array([row['source_center_s'] for row in rows])
        assert scores.shape == (len(rows), len(grid)) and np.isfinite(scores).all()
        np.testing.assert_array_equal(angles, grid[scores.argmax(axis=1)])
        if expected_times is None:
            expected_times, expected_active, expected_grid = times, active, grid
        else:
            np.testing.assert_array_equal(times, expected_times)
            np.testing.assert_array_equal(active, expected_active)
            np.testing.assert_array_equal(grid, expected_grid)
        summary = dict(
            take_id=take['take_id'], sequence=take['sequence'], repeat=take['repeat'],
            planned_height_offset_m=take['height_offset_m'],
            planned_horizontal_distance_m=take['horizontal_distance_m'],
            alignment_pearson=alignment['pearson'],
            **summarize_bearings(rows, True, None, take['nominal_azimuth_deg']),
        )
        pairs = active[:-1] & active[1:]
        changes = np.abs((np.diff(angles) + 180) % 360 - 180)
        summary['adjacent_active_pairs'] = int(pairs.sum())
        summary['adjacent_jump_over_15deg_count'] = int(np.sum((changes > 15) & pairs))
        summary['active_mean_offset_from_nominal_deg'] = signed_difference(
            summary['active_circular_mean_deg'], take['nominal_azimuth_deg']
        )
        folder = args.output / 'takes' / take['take_id']
        folder.mkdir(parents=True)
        write_csv(folder / 'frames.csv', rows)
        np.savez_compressed(folder / 'maps.npz', scores=scores, grid_deg=grid)
        np.savez_compressed(folder / 'alignment.npz', **evidence)
        (folder / 'manifest.json').write_text(json.dumps(dict(
            kind='height_capture_bearing', take=take, input=input_record,
            alignment=alignment, summary=summary,
            truth_policy='No independent per-take measured xy; report nominal 30-degree deviations only.',
        ), indent=2) + '\n')
        summaries.append(summary)
        print(f"{take['take_id']}: mean={summary['active_circular_mean_deg']:.3f} deg, std={summary['active_circular_std_deg']:.3f} deg, jumps={summary['adjacent_jump_over_15deg_count']}, active={active.sum()}", flush=True)
    baselines = {r['repeat']: r for r in summaries if r['planned_height_offset_m'] == 0}
    for row in summaries:
        baseline = baselines[row['repeat']]
        row['zero_height_baseline_take_id'] = baseline['take_id']
        row['delta_mean_direction_deg'] = signed_difference(row['active_circular_mean_deg'], baseline['active_circular_mean_deg'])
        row['delta_circular_std_deg'] = row['active_circular_std_deg'] - baseline['active_circular_std_deg']
    write_csv(args.output / 'take_summary.csv', summaries)
    height_rows = []
    for height in (0, 0.5, 1):
        selected = [r for r in summaries if r['planned_height_offset_m'] == height]
        means = np.array([r['active_circular_mean_deg'] for r in selected])
        take_mean = float(np.rad2deg(np.angle(np.exp(1j * np.deg2rad(means)).mean())) % 360)
        offsets = (means - 30 + 180) % 360 - 180
        deltas = [r['delta_mean_direction_deg'] for r in selected]
        height_rows.append(dict(
            planned_height_offset_m=height, independent_takes=3,
            equal_take_weight_mean_direction_deg=take_mean,
            take_mean_offset_min_deg=float(offsets.min()),
            take_mean_offset_max_deg=float(offsets.max()),
            delta_mean_direction_min_deg=min(deltas), delta_mean_direction_max_deg=max(deltas),
            mean_within_take_circular_std_deg=float(np.mean([r['active_circular_std_deg'] for r in selected])),
            adjacent_jump_over_15deg_count=sum(r['adjacent_jump_over_15deg_count'] for r in selected),
        ))
    write_csv(args.output / 'height_summary.csv', height_rows)
    manifest = dict(
        kind='height_realworld_first_comparison', schema_version=1,
        session=str(args.session), capture_date_kst='2026-11-03',
        session_plan_sha256=sha256(plan_path), measurements_sha256=sha256(args.session / 'measurements.csv'),
        source_wav=str(source_path), source_sha256=sha256(source_path),
        source_content_interval_s=plan['source_content_interval_s'],
        geometry_file=str(geometry_path), geometry_sha256=sha256(geometry_path),
        geometry_evidence=geo_metadata['evidence_status'],
        settings=settings, speed_of_sound_m_s=343, seed=None,
        seed_note='Deterministic analysis of recorded inputs; no synthetic noise or frame sampling.',
        measured_array_plane_height_m=plan['measured_array_plane_height_m'],
        pose_policy='Height/xy targets identify conditions; exact source positions, volume and phone orientation were not independently measured. Per-take unreported fields remain blank.',
        truth_policy='Nominal 30-degree deviation, not calibrated angular accuracy.',
        frame_truth_policy='Static nominal horizontal direction at every analysis-window centre; elevation is not estimated.',
        comparison_policy='Full common source-active mask; same-repeat zero-height baseline; take is replication unit. Adjacent jumps require both consecutive frames active and strictly >15 degrees.',
        normalization='No input normalization, channel mixing, denoising, energy gating or temporal smoothing.',
        frame_count_per_take=len(expected_times), active_frames_per_take=int(expected_active.sum()),
        selected_source_frame_centres_s=expected_times.tolist(),
        source_active_mask=expected_active.tolist(), inputs=inputs,
        thread_limits={k: os.environ.get(k) for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS')},
    )
    (args.output / 'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    for record in inputs:
        assert sha256(Path(record['wav'])) == record['sha256']
    finalize_run(args.output, root, dict(command='height-capture-first-comparison', session=args.session, output=args.output), identity)
    print(f'Saved: {args.output}', flush=True)


if __name__ == '__main__':
    main()
