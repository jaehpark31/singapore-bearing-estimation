"""Measured poses must rotate microphones and preserve input waveform level."""

import unittest
import numpy as np
from bearing_estimation.acoustics.measured import room_coordinates, render_measured_room
from bearing_estimation.geometry.arrays import uma16_v2_mic_numbered
from bearing_estimation.estimators.api import FrameEstimator


class MeasuredSimulationTests(unittest.TestCase):
    def setUp(self):
        self.geometry = uma16_v2_mic_numbered()

    def test_room_rotation_and_local_azimuth_use_actual_noncentral_pose(self):
        microphones, pose = room_coordinates(
            self.geometry, (4, 6, 2.5), (1, 2, 0.45), 90, (2, 2, 0.45)
        )
        np.testing.assert_allclose(microphones[0], [0.979, 1.937, 0.45])
        self.assertAlmostEqual(pose["source_horizontal_azimuth_local_deg"], 270)
        self.assertAlmostEqual(pose["source_distance_m"], 1)
        self.assertAlmostEqual(pose["source_elevation_deg"], 0)

    def test_outside_room_and_undefined_horizontal_direction_are_rejected(self):
        for center, source in [
            ((0.01, 2, 0.45), (2, 2, 0.45)),
            ((1, 2, 0.45), (5, 2, 0.45)),
            ((1, 2, 0.45), (1, 2, 1)),
        ]:
            with self.subTest(center=center, source=source), self.assertRaises(ValueError):
                room_coordinates(self.geometry, (4, 6, 2.5), center, 0, source)

    def test_direct_path_rendering_and_pra_agree_in_rotated_local_frame(self):
        rate = 16000
        source = np.random.default_rng(89).normal(scale=0.03, size=rate)
        center = np.array([2, 3, 0.45])
        angle = np.deg2rad(100)
        position = center + np.array([np.cos(angle), np.sin(angle), 0])
        audio, pose = render_measured_room(
            self.geometry, source, rate, (4, 6, 2.5), center, 30, position, 1.0, 0
        )
        self.assertEqual(audio.shape[1], 16)
        self.assertGreater(len(audio), len(source))
        self.assertAlmostEqual(pose["source_horizontal_azimuth_local_deg"], 70)
        frame = audio[round(0.3 * rate) : round(0.34 * rate)].T
        result = FrameEstimator(
            self.geometry, sample_rate_hz=rate, frame_samples=len(frame[0])
        ).predict(frame)
        self.assertLessEqual(abs((result.azimuth_deg - 70 + 180) % 360 - 180), 4)
        doubled, _ = render_measured_room(
            self.geometry, source * 2, rate, (4, 6, 2.5), center, 30, position, 1.0, 0
        )
        np.testing.assert_allclose(doubled, audio * 2, rtol=1e-10, atol=1e-12)


if __name__ == "__main__":
    unittest.main()
