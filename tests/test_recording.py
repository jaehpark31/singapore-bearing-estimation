"""Recorded-WAV alignment with different native rates, polarity changes and invalid spans."""

import unittest
import numpy as np
from scipy.signal import lfilter, resample_poly
from bearing_estimation.evaluation.recording import inspect_recording


class RecordingInspectionTests(unittest.TestCase):
    def setUp(self):
        self.rate = 16000
        rng = np.random.default_rng(47)
        time = np.arange(2 * self.rate) / self.rate
        envelope = sum(
            np.exp(-(((time - centre) / width) ** 2))
            for centre, width in ((0.35, 0.07), (0.7, 0.13), (1.1, 0.08), (1.45, 0.1))
        )
        self.reference = envelope * rng.normal(size=len(time)) * 0.1
        filtered = lfilter([0.3, 0.5, 0.2], [1], self.reference)
        self.audio = rng.normal(scale=1e-5, size=(5 * self.rate, 3))
        delay = round(1.53 * self.rate)
        # Opposite polarity channels would cancel if alignment mixed waveforms.
        self.audio[delay : delay + len(filtered)] += filtered[:, None] * np.array(
            [0.03, -0.03, 0.02]
        )

    def inspect(self, **options):
        arguments = dict(
            audio=self.audio,
            sample_rate_hz=self.rate,
            reference=self.reference,
            reference_rate_hz=self.rate,
            reference_interval_s=(0.2, 1.8),
            background_interval_s=(0, 1),
        )
        arguments.update(options)
        return inspect_recording(**arguments)

    def test_recovers_delay_despite_response_and_channel_polarity(self):
        report, rows, evidence = self.inspect()
        self.assertAlmostEqual(report["aligned_playback_window_candidate_s"][0], 1.73, delta=0.02)
        self.assertAlmostEqual(report["estimated_playback_file_origin_s"], 1.53, delta=0.02)
        self.assertGreater(report["alignment_pearson"], 0.95)
        self.assertGreater(min(row["band_power_contrast_db"] for row in rows), 20)
        self.assertEqual(report["max_near_full_scale_fraction"], 0)
        self.assertTrue(np.isfinite(evidence["alignment_scores"]).all())

    def test_accepts_different_reference_and_recording_sample_rates(self):
        report, _, _ = self.inspect(
            audio=resample_poly(self.audio, 1, 2, axis=0), sample_rate_hz=8000
        )
        self.assertAlmostEqual(report["aligned_playback_window_candidate_s"][0], 1.73, delta=0.02)

    def test_rejects_background_contaminated_by_playback(self):
        with self.assertRaisesRegex(ValueError, "overlaps"):
            self.inspect(background_interval_s=(2, 3))

    def test_rejects_silent_reference_nonfinite_audio_and_truncated_capture(self):
        for changed in (
            dict(reference=np.zeros_like(self.reference)),
            dict(audio=np.full_like(self.audio, np.nan)),
            dict(audio=self.audio[: self.rate], background_interval_s=(0, 0.5)),
            dict(reference_interval_s=(0, 3)),
        ):
            with self.subTest(changed=list(changed)):
                with self.assertRaises(ValueError):
                    self.inspect(**changed)


if __name__ == "__main__":
    unittest.main()
