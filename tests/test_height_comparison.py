"""Pairing must preserve source-time evidence and never bridge inactive gaps."""

from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import numpy as np
from bearing_estimation.evaluation.height_comparison import series_summary
from bearing_estimation.io.height_comparison import pair_active_frames
from bearing_estimation.io.height_study import load_height_case
from bearing_estimation.io.tables import write_csv
from bearing_estimation.visualization.height_comparison import comparison_payload


def case(times, angles, active):
    grid = np.array([0, 90], dtype=float)
    return dict(
        grid=grid,
        times=np.array(times),
        active=np.array(active),
        rows=[
            dict(estimated_deg=a, reference_active=b, source_center_s=t)
            for t, a, b in zip(times, angles, active)
        ],
        scores=np.array([[2, 1] if a == 0 else [1, 2] for a in angles], dtype=float),
    )


class HeightComparisonTests(unittest.TestCase):
    def test_saved_csv_types_have_same_summary_as_in_memory_frames(self):
        original = case([2.02, 2.04, 2.08], [0, 0, 90], [True] * 3)
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "manifest.json").write_text(json.dumps({}))
            write_csv(root / "frames.csv", original["rows"])
            np.savez(root / "maps.npz", grid_deg=original["grid"], scores=original["scores"])
            restored = load_height_case(root)
            self.assertEqual(series_summary(restored, 0, 0.02), series_summary(original, 0, 0.02))

    def test_full_real_interval_pairs_with_all_active_simulation(self):
        real = case([2.02, 2.04, 2.06, 2.08], [0, 0, 90, 90], [True, True, False, True])
        sim = case([2.02, 2.04, 2.08], [0, 0, 90], [True] * 3)
        a, b = pair_active_frames(real, sim)
        np.testing.assert_array_equal(a["times"], b["times"])
        np.testing.assert_array_equal(a["scores"], b["scores"])
        self.assertEqual(len(real["rows"]), 4)
        for data in (a, b):
            metrics = series_summary(data, 0, 0.02)
            self.assertEqual(metrics["adjacent_active_pairs"], 1)
            self.assertEqual(metrics["jumps_over_15deg"], 0)

    def test_sparse_shifted_or_other_grid_simulation_is_rejected(self):
        real = case([2.02, 2.04, 2.08], [0, 0, 90], [True] * 3)
        invalid = [
            case([2.02, 2.08], [0, 90], [True] * 2),
            case([2.03, 2.05, 2.09], [0, 0, 90], [True] * 3),
        ]
        other_grid = deepcopy(real)
        other_grid["grid"] = np.array([0, 180])
        invalid.append(other_grid)
        for simulated in invalid:
            with self.subTest(times=simulated["times"], grid=simulated["grid"]):
                with self.assertRaisesRegex(ValueError, "identical complete active"):
                    pair_active_frames(real, simulated)

    def test_two_transitions_are_distinct_from_one_excursion(self):
        data = case([2.02, 2.04, 2.06, 2.10], [0, 90, 0, 90], [True] * 4)
        summary = series_summary(data, 0, 0.02)
        self.assertEqual(summary["adjacent_active_pairs"], 2)
        self.assertEqual(summary["jumps_over_15deg"], 2)

    def test_payload_keeps_raw_score_precision_and_peak_order(self):
        saved = case([2.02, 2.04], [0, 90], [True] * 2)
        saved["scores"] = np.array([[1.00000000001, 1], [1, 1.00000000002]])
        data = dict(
            series=[dict(id="example", kind="real", case=saved)],
            heights=[0],
            repeats=[1],
            times=saved["times"],
            grid=saved["grid"],
            hop_s=0.02,
            nominal_deg=30,
            distance_m=0.5,
            real_manifest=dict(
                source_content_interval_s=[2, 3], source_sha256="a", geometry_sha256="b"
            ),
            sim_manifest=dict(
                config=dict(
                    scenes=[dict(room_m=[3, 4, 2], array_center_m=[1, 2, 0.45], array_yaw_deg=0)],
                    models=[],
                ),
                all_source_frame_centres_s=[2.02, 2.04],
            ),
            comparisons=[],
            plan=dict(measured_array_plane_height_m=0.45),
        )
        payload = comparison_payload(data)
        restored = np.array(payload["series"][0]["scores"])
        np.testing.assert_array_equal(restored, saved["scores"])
        np.testing.assert_array_equal(restored.argmax(axis=1), [0, 1])


if __name__ == "__main__":
    unittest.main()
