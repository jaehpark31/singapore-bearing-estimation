"""Checks that protect interpretation of the geometry and benchmark output."""

import unittest
import numpy as np
from bearing_estimation.audio.waveforms import add_noise
from bearing_estimation.geometry.arrays import uma16_v2_documented, uma8_proxy
from bearing_estimation.estimators.srp import SRPPhat
from bearing_estimation.estimators.api import FrameEstimator
from bearing_estimation.evaluation.metrics import circular_error_deg


class GeometryAndEstimatorTests(unittest.TestCase):
    def test_proxy_has_seven_perimeter_microphones_and_no_center(self):
        proxy = uma8_proxy(36)
        self.assertEqual(proxy.channels, 7)
        radii = np.linalg.norm(proxy.xyz_m[:, :2], axis=1)
        self.assertTrue(np.allclose(radii, 0.036))
        self.assertIn("assumed", proxy.evidence)
        self.assertAlmostEqual(uma16_v2_documented().aperture_m, np.sqrt(2) * 0.126)

    def test_srp_recovers_known_plane_wave_direction(self):
        geometry = uma8_proxy(36)
        (sample_rate, samples, truth) = (48000, 1920, 58)
        rng = np.random.default_rng(25)
        source = rng.normal(size=samples)
        f = np.fft.rfftfreq(samples, 1 / sample_rate)
        direction = np.array([np.cos(np.deg2rad(truth)), np.sin(np.deg2rad(truth)), 0])
        delays = -(geometry.xyz_m @ direction) / 343
        channel_spectrum = np.fft.rfft(source)[None, :] * np.exp(
            -2j * np.pi * delays[:, None] * f[None, :]
        )
        frame = np.fft.irfft(channel_spectrum, n=samples, axis=1)
        (estimate, _) = SRPPhat(geometry, sample_rate, samples, grid_deg=2).estimate(frame)
        self.assertLessEqual(circular_error_deg(estimate, truth), 2)

    def test_active_power_snr_matches_requested_value(self):
        rng = np.random.default_rng(5)
        clean = rng.normal(size=(7, 8000))
        active = np.zeros(8000, dtype=bool)
        active[1000:5000] = True
        mixed = add_noise(clean, "white", 5, 22, 16000, active)
        signal_power = np.mean(clean[:, active] ** 2)
        noise_power = np.mean((mixed[:, active] - clean[:, active]) ** 2)
        self.assertAlmostEqual(10 * np.log10(signal_power / noise_power), 5, places=9)

    def test_default_estimator_recovers_signed_bearings_with_pra(self):
        geometry = uma16_v2_documented()
        sample_rate, samples = 48000, 1920
        source = np.random.default_rng(25).normal(size=samples)
        frequency = np.fft.rfftfreq(samples, 1 / sample_rate)
        estimator = FrameEstimator(geometry)
        for truth in (0, 58, 180, 302):
            with self.subTest(truth_deg=truth):
                angle = np.deg2rad(truth)
                direction = np.array([np.cos(angle), np.sin(angle), 0])
                delays = -(geometry.xyz_m @ direction) / 343
                spectrum = np.fft.rfft(source)[None, :] * np.exp(
                    -2j * np.pi * delays[:, None] * frequency[None, :]
                )
                frame = np.fft.irfft(spectrum, n=samples, axis=1)
                result = estimator.predict(frame)
                self.assertEqual(result.method, "pra")
                self.assertIsNone(result.peak_margin)
                self.assertLessEqual(circular_error_deg(result.azimuth_deg, truth), 2)


if __name__ == "__main__":
    unittest.main()
