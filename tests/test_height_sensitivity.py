"""Physical invariants, paired source-clock noise and saved-evidence integrity."""

import json
from pathlib import Path
import tempfile
import unittest
import numpy as np
from bearing_estimation.acoustics.measured import render_measured_room
from bearing_estimation.evaluation.height import (
    noisy_aligned_audio,
    bearing_metrics,
    add_height_deltas,
    paired_map_difference,
)
from bearing_estimation.evaluation.dataset_recording import estimate_dataset_band
from bearing_estimation.geometry.arrays import uma16_v2_mic_numbered
from bearing_estimation.geometry.height import height_poses
from bearing_estimation.io.height_study import load_height_case
from bearing_estimation.io.tables import write_csv


class HeightSensitivityTests(unittest.TestCase):
    def test_selected_frames_preserve_full_run_scores_and_source_times(self):
        rate = 16000
        reference = np.random.default_rng(19).normal(scale=0.01, size=2560)
        audio = np.tile(reference[:, None], (1, 16))
        alignment = dict(first=0, last=len(reference), first_ref=0, last_ref=len(reference))
        common = (audio, reference, rate, uma16_v2_mic_numbered(), alignment, [300, 4000])
        full_rows, full_scores, _ = estimate_dataset_band(*common)
        indices = [0, 3, 6]
        rows, scores, _ = estimate_dataset_band(*common, frame_indices=indices)
        np.testing.assert_array_equal(scores, full_scores[indices])
        self.assertEqual([r["frame_index"] for r in rows], indices)
        self.assertEqual(
            [r["source_center_s"] for r in rows], [full_rows[i]["source_center_s"] for i in indices]
        )
        with self.assertRaises(ValueError):
            estimate_dataset_band(*common, frame_indices=[0, 0])
        with self.assertRaises(ValueError):
            estimate_dataset_band(*common, frame_indices=np.array([6, 0], dtype=np.uint64))

    def test_map_comparison_requires_paired_times_and_ignores_inactive_frames(self):
        real = dict(
            grid=np.array([0, 180]),
            active=np.array([True, False]),
            times=np.array([2.02, 2.04]),
            scores=np.array([[1, 0], [0, 1]]),
        )
        sim = dict(real, scores=np.array([[3, 1], [8, 0]]))
        metrics = paired_map_difference(sim, real)
        self.assertEqual(metrics["mean_sim_real_peak_difference_deg"], 0)
        self.assertAlmostEqual(metrics["normalized_map_mean_absolute_difference"], 0)
        sim["times"] = real["times"] + 0.02
        with self.assertRaisesRegex(ValueError, "identical source times"):
            paired_map_difference(sim, real)

    def test_vertical_sweep_preserves_horizontal_truth_and_rejects_invalid_positions(self):
        config = dict(
            height_offsets_m=[0, 0.5, -0.5],
            scenes=[
                dict(
                    name="test",
                    room_m=[6, 5, 3],
                    array_center_m=[3, 2.5, 1.2],
                    array_yaw_deg=90,
                    horizontal_distances_m=[1],
                    azimuths_deg=[30],
                )
            ],
        )
        poses = height_poses(config, uma16_v2_mic_numbered())
        for pose in poses:
            self.assertAlmostEqual(pose["room_pose"]["source_horizontal_azimuth_local_deg"], 30)
            self.assertAlmostEqual(pose["horizontal_distance_m"], 1)
        self.assertAlmostEqual(poses[1]["elevation_deg"], -poses[2]["elevation_deg"])
        self.assertAlmostEqual(poses[1]["slant_distance_m"], np.sqrt(1.25))
        config["height_offsets_m"] = [0, 2]
        with self.assertRaises(ValueError):
            height_poses(config, uma16_v2_mic_numbered())
        config["height_offsets_m"] = [0]
        config["scenes"][0]["horizontal_distances_m"] = [0]
        with self.assertRaises(ValueError):
            height_poses(config, uma16_v2_mic_numbered())

    def test_ideal_direct_rendering_is_identical_above_and_below_planar_array(self):
        geometry = uma16_v2_mic_numbered()
        source = np.random.default_rng(2).normal(scale=0.02, size=4000)
        common = (geometry, source, 16000, [6, 5, 3], [3, 2.5, 1.2], 0)
        above, _ = render_measured_room(*common, [4, 3, 1.7], 1, 0)
        below, _ = render_measured_room(*common, [4, 3, 0.7], 1, 0)
        # PRA's image-source coordinates use finite precision; compare waveform
        # energy, rather than demanding bitwise symmetry of fractional delays.
        relative_difference = np.linalg.norm(above - below) / np.linalg.norm(above)
        self.assertLess(relative_difference, 1e-4)

    def test_noise_has_requested_snr_and_identical_source_clock_samples(self):
        rng = np.random.default_rng(3)
        signal = rng.normal(size=(200, 3))
        mask = np.arange(200) % 3 == 0
        first = np.zeros((250, 3))
        second = np.zeros((300, 3))
        first[20:220] = signal
        second[50:250] = signal * 2
        a, snr_a = noisy_aligned_audio(first, dict(first=20, last=220), mask, 48000, 20, 17)
        b, snr_b = noisy_aligned_audio(second, dict(first=50, last=250), mask, 48000, 20, 17)
        self.assertAlmostEqual(snr_a, 20)
        self.assertAlmostEqual(snr_b, 20)
        np.testing.assert_allclose(a[20:220] * 2, b[50:250])
        np.testing.assert_array_equal(a[:20], first[:20])

    def test_circular_metrics_ignore_inactive_frames_and_pair_only_same_condition(self):
        rows = [
            dict(estimated_deg=v, reference_active=a)
            for v, a in [(359, True), (1, True), (180, False)]
        ]
        metrics = bearing_metrics(rows, 0)
        self.assertEqual(metrics["mae_deg"], 1)
        self.assertAlmostEqual(metrics["circular_bias_deg"], 0)
        common = dict(
            scene="test", model="direct", horizontal_distance_m=1, azimuth_deg=0, noise_seed=None
        )
        summaries = [
            dict(**common, height_offset_m=0, **metrics),
            dict(
                **common,
                height_offset_m=1,
                **bearing_metrics([dict(estimated_deg=20, reference_active=True)], 0),
            ),
        ]
        add_height_deltas(summaries)
        self.assertEqual(summaries[1]["delta_mae_deg"], 19)
        self.assertEqual(summaries[1]["delta_failure_over_15deg_fraction"], 1)

    def test_saved_map_peak_disagreement_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "manifest.json").write_text(json.dumps({}))
            write_csv(
                root / "frames.csv",
                [dict(estimated_deg=0, source_center_s=2.02, reference_active=True)],
            )
            np.savez(root / "maps.npz", grid_deg=[0, 180], scores=[[0, 1]])
            with self.assertRaisesRegex(ValueError, "inconsistent"):
                load_height_case(root)


if __name__ == "__main__":
    unittest.main()
