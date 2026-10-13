"""Physics bookkeeping checks for the scripted dynamic pilot."""

import unittest
import numpy as np
from bearing_estimation.geometry.motion import local_truth
from bearing_estimation.acoustics.moving import (
    partition_weights,
    render_weighted_rirs,
    snapshot_knots,
)
from bearing_estimation.evaluation.sampling import select_frame_indices
from bearing_estimation.geometry.arrays import uma8_proxy


class DynamicTests(unittest.TestCase):
    def test_partition_of_unity_preserves_continuous_signal(self) -> None:
        rng = np.random.default_rng(7)
        dry = rng.normal(size=101)
        knots = snapshot_knots(len(dry), 1000, 24)
        weights = np.zeros(len(dry))
        for index in range(len(knots)):
            (start, local) = partition_weights(knots, index, len(dry))
            weights[start : start + len(local)] += local
        np.testing.assert_allclose(weights, 1.0, atol=1e-14)
        geo = uma8_proxy(36)
        snapshots = [{geo.name: [np.array([1.0])] * geo.channels} for _ in knots]
        rendered = render_weighted_rirs(dry, knots, snapshots, [geo])[geo.name]
        np.testing.assert_allclose(rendered, np.tile(dry, (geo.channels, 1)), atol=1e-12)

    def test_robot_local_truth_uses_frame_time_yaw(self) -> None:
        condition = {
            "duration_s": 2.0,
            "robot_start_m": [0, 0, 1],
            "robot_end_m": [0, 0, 1],
            "source_start_m": [1, 0, 1],
            "source_end_m": [0, 1, 1],
            "yaw_start_deg": 0,
            "yaw_end_deg": 90,
        }
        (local, world, distance, _, _) = local_truth(condition, 1.0)
        self.assertAlmostEqual(world, 45)
        self.assertAlmostEqual(local, 0)
        self.assertAlmostEqual(distance, np.sqrt(0.5))

    def test_limited_frames_cover_whole_trajectory(self) -> None:
        np.testing.assert_array_equal(select_frame_indices(149, 3), [0, 74, 148])
        np.testing.assert_array_equal(select_frame_indices(149, 1), [74])
        np.testing.assert_array_equal(select_frame_indices(4, None), [0, 1, 2, 3])


if __name__ == "__main__":
    unittest.main()
