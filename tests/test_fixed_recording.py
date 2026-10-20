"""Measured-pose scores must not depend on truth, background or display annotations."""

import unittest
import numpy as np
from bearing_estimation.acoustics.measured import render_measured_room
from bearing_estimation.evaluation.fixed_recording import fixed_bearing_frames
from bearing_estimation.evaluation.recorded_signal import relative_gcc_delays
from bearing_estimation.geometry.arrays import Geometry, uma16_v2_mic_numbered


class FixedRecordingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rate = 16000
        cls.geometry = uma16_v2_mic_numbered()
        rng = np.random.default_rng(113)
        source = rng.normal(scale=0.04, size=round(1.5 * cls.rate))
        source[: round(0.2 * cls.rate)] = 0
        source[round(0.65 * cls.rate) : round(0.8 * cls.rate)] = 0
        source[round(1.2 * cls.rate) :] = 0
        cls.reference = source
        angle = np.deg2rad(58)
        center = np.array([2, 3, 0.45])
        position = center + np.array([np.cos(angle), np.sin(angle), 0])
        rendered, _ = render_measured_room(
            cls.geometry, source, cls.rate, (4, 6, 2.5), center, 0, position, 1.0, 0
        )
        cls.audio = np.pad(rendered, ((round(0.27 * cls.rate), 0), (0, 0)))
        cls.background = rng.normal(scale=1e-6, size=(cls.rate, 16))
        cls.result = fixed_bearing_frames(
            cls.audio, cls.rate, cls.reference, (0.1, 1.4), cls.geometry, 58, cls.background
        )

    def test_source_clock_raw_peaks_and_active_error_stats(self):
        rows, scores, grid, summary, analysis, _ = self.result
        self.assertAlmostEqual(rows[0]["source_center_s"], 0.12)
        self.assertLess(abs(rows[0]["frame_center_s"] - 0.39), 0.03)
        np.testing.assert_array_equal(
            grid[np.argmax(scores, axis=1)], [row["estimated_deg"] for row in rows]
        )
        self.assertLessEqual(summary["active_mae_deg"], 4)
        self.assertEqual(analysis["temporal_average_maps"], 1)
        self.assertTrue(any(not row["reference_active"] for row in rows))
        self.assertTrue(
            all(row["error_deg"] is None for row in rows if not row["reference_active"])
        )
        self.assertTrue(summary["alignment_passes_review_heuristic"])

    def test_truth_and_background_change_reporting_without_changing_predictions(self):
        altered = fixed_bearing_frames(
            self.audio,
            self.rate,
            self.reference,
            (0.1, 1.4),
            self.geometry,
            170,
            self.background * 10,
        )
        np.testing.assert_allclose(altered[1], self.result[1], rtol=0, atol=0)
        self.assertGreater(altered[3]["active_mae_deg"], 100)
        self.assertAlmostEqual(
            altered[0][0]["band_power_contrast_db"],
            self.result[0][0]["band_power_contrast_db"] - 20,
        )

    def test_noiseless_simulation_needs_no_manufactured_background(self):
        result = fixed_bearing_frames(
            self.audio, self.rate, self.reference, (0.1, 1.4), self.geometry, 58
        )
        self.assertTrue(all(row["band_power_contrast_db"] is None for row in result[0]))
        self.assertIsNone(result[4]["background_band_power"])

    def test_relative_gcc_delay_sign_and_spacing_limited_peaks(self):
        rng = np.random.default_rng(71)
        source = rng.normal(size=self.rate)
        audio = np.column_stack([source, np.roll(source, 3), np.roll(source, -4)])
        geometry = Geometry(
            "lag_test",
            np.array([[-0.08, 0, 0], [0, 0, 0], [0.08, 0, 0]]),
            "synthetic",
            "spacing-limited synthetic test",
        )
        rows = [
            dict(frame_start_s=float(t), reference_active=True) for t in np.arange(0.1, 0.8, 0.02)
        ]
        lag = relative_gcc_delays(audio, self.rate, geometry, rows, 640)
        np.testing.assert_allclose(lag, [0, 3, -4], atol=0.125)


if __name__ == "__main__":
    unittest.main()
