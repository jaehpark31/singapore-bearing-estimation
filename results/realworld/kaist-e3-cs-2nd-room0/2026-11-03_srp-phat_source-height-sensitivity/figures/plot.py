"""Redraw the first height capture comparison from saved estimates only."""

import argparse
import json
from pathlib import Path
import shutil

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
import numpy as np

from bearing_estimation.io.files import sha256
from bearing_estimation.io.provenance import capture_identity, finalize_run
from bearing_estimation.io.tables import read_csv
from bearing_estimation.visualization.style import configure_style


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    root = Path.cwd().resolve()
    assert args.output.resolve().is_relative_to(root / 'outputs')
    identity = capture_identity(root)
    manifest = json.loads((args.run / 'manifest.json').read_text())
    assert manifest['kind'] == 'height_realworld_first_comparison'
    run = json.loads((args.run / 'run.json').read_text())
    for path, digest in run['artifacts_sha256'].items():
        assert sha256(args.run / path) == digest
    summaries = read_csv(args.run / 'take_summary.csv')
    data = {}
    for row in summaries:
        folder = args.run / 'takes' / row['take_id']
        frames = read_csv(folder / 'frames.csv')
        times = np.array([float(r['source_center_s']) for r in frames])
        angles = np.array([float(r['estimated_deg']) for r in frames])
        active = np.array([r['reference_active'] == 'True' for r in frames])
        assert int(active.sum()) == manifest['active_frames_per_take']
        with np.load(folder / 'maps.npz', allow_pickle=False) as maps:
            np.testing.assert_array_equal(angles, maps['grid_deg'][maps['scores'].argmax(axis=1)])
        data[row['take_id']] = (times, angles, active)
    args.output.mkdir(parents=True, exist_ok=False)
    shutil.copy2(__file__, args.output / 'plot.py')
    configure_style()
    colors = ['#007C91', '#B75726', '#7954A2']
    fig, axes = plt.subplots(2, 2, figsize=(12, 8), sharex=True)
    panels = [
        ('active_mean_offset_from_nominal_deg', 'Mean direction offset [deg]\n(relative to nominal 30 deg)'),
        ('active_circular_std_deg', 'Within-take circular\nstandard deviation [deg]'),
        ('delta_mean_direction_deg', 'Mean direction change [deg]\n(relative to same-repeat height 0 m)'),
        ('adjacent_jump_over_15deg_count', 'Adjacent active-frame jumps\n>15 deg [count]'),
    ]
    for ax, (field, label) in zip(axes.flat, panels):
        for repeat, color in zip((1, 2, 3), colors):
            rows = sorted([r for r in summaries if int(r['repeat']) == repeat], key=lambda r: float(r['planned_height_offset_m']))
            ax.plot([float(r['planned_height_offset_m']) for r in rows], [float(r[field]) for r in rows], 'o-', color=color, label=f'Repeat {repeat}', lw=1.5, alpha=0.85)
        ax.set_ylabel(label)
        ax.set_xticks([0, 0.5, 1])
        ax.grid(alpha=0.2)
        if field in ('active_mean_offset_from_nominal_deg', 'delta_mean_direction_deg'):
            ax.axhline(0, color='#777777', lw=0.8, ls='--')
        else:
            ax.set_ylim(bottom=-0.1)
        if field.endswith('_count'):
            ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    axes[0, 0].legend(frameon=False)
    for ax in axes[-1]:
        ax.set_xlabel('Planned source height relative to array [m]')
    fig.suptitle('First height capture | horizontal range 0.5 m, nominal azimuth +30 deg\nPRA SRP-PHAT, 300-4000 Hz, full source-active interval (218 frames per take)', fontsize=12)
    fig.text(0.5, 0.015, 'Three repositioned takes per height; lines join repeats. Nominal deviations, not calibrated accuracy. No confidence intervals.', ha='center', fontsize=9)
    fig.tight_layout(rect=[0, 0.045, 1, 0.92])
    fig.savefig(args.output / 'height_take_comparison.png', dpi=170)
    plt.close(fig)

    all_offsets = np.concatenate([((angles[active] - 30 + 180) % 360 - 180) for times, angles, active in data.values()])
    limits = (min(float(all_offsets.min()), 0)-2, max(float(all_offsets.max()), 0)+2)
    fig, axes = plt.subplots(3, 1, figsize=(12, 8), sharex=True, sharey=True)
    for ax, height in zip(axes, (0, 0.5, 1)):
        for repeat, color in zip((1, 2, 3), colors):
            row = next(r for r in summaries if int(r['repeat']) == repeat and float(r['planned_height_offset_m']) == height)
            times, angles, active = data[row['take_id']]
            offsets = (angles - 30 + 180) % 360 - 180
            offsets[~active] = np.nan
            ax.plot(times, offsets, '.-', color=color, ms=2, lw=0.7, alpha=0.75, label=f'Repeat {repeat}')
        ax.axhline(0, color='#555555', lw=0.8, ls='--')
        ax.set_title(f'Relative height {height:g} m', loc='left', fontsize=11)
        ax.set_ylabel('Offset from 30 deg [deg]')
        ax.set_ylim(*limits)
        ax.grid(alpha=0.2)
    axes[0].legend(ncol=3, frameon=False, loc='upper right')
    axes[-1].set_xlabel('Canonical source frame-centre time [s] (includes 2 s leading padding)')
    fig.suptitle('Source-aligned active-frame bearing estimates | all nine takes\nInactive frames omitted; no smoothing; same vertical scale in all panels', fontsize=12)
    fig.tight_layout(rect=[0, 0, 1, 0.92])
    fig.savefig(args.output / 'source_aligned_bearings.png', dpi=170)
    plt.close(fig)
    (args.output / 'manifest.json').write_text(json.dumps(dict(
        kind='height_capture_first_comparison_figures', numerical_run=str(args.run),
        numerical_manifest_sha256=sha256(args.run / 'manifest.json'),
        numerical_run_record_sha256=sha256(args.run / 'run.json'),
        policy='Saved estimates only; no estimator calls, smoothing, normalization of original audio, or frame re-selection.',
    ), indent=2)+'\n')
    finalize_run(args.output, root, dict(command='plot-height-capture-first-comparison', run=args.run, output=args.output), identity)
    print(f'Saved figures: {args.output}')


if __name__ == '__main__':
    main()
