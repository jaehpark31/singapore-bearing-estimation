"""Recorded frame convention, explicit geometry assumptions and replay evidence integrity."""

import json
from pathlib import Path
import tempfile
import unittest
import numpy as np
from bearing_estimation.evaluation.recorded_bearing import estimate_recorded_frames
from bearing_estimation.geometry.arrays import uma16_v2_mic_numbered
from bearing_estimation.io.recordings import read_channel_geometry, load_recorded_bearings
from bearing_estimation.io.tables import write_csv


class RecordedBearingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.geometry = uma16_v2_mic_numbered()
        cls.rate = 16000
        rng = np.random.default_rng(31)
        source = np.zeros(2 * cls.rate)
        source[cls.rate : round(1.6 * cls.rate)] = rng.normal(
            scale=0.03, size=round(0.6 * cls.rate)
        )
        angle = np.deg2rad(58)
        direction = np.array([np.cos(angle), np.sin(angle), 0])
        delay = -(cls.geometry.xyz_m @ direction) / 343
        frequency = np.fft.rfftfreq(len(source), 1 / cls.rate)
        spectrum = np.fft.rfft(source)[:, None] * np.exp(
            -2j * np.pi * frequency[:, None] * delay[None, :]
        )
        cls.audio = np.fft.irfft(spectrum, n=len(source), axis=0)
        cls.audio += rng.normal(scale=1e-5, size=cls.audio.shape)
        cls.result = estimate_recorded_frames(
            cls.audio, cls.rate, cls.geometry, (0.8, 1.8), (0, 0.5)
        )

    def test_pra_estimates_use_window_centres_and_background_gate_without_truth(self):
        rows, maps, grid, summary, analysis = self.result
        self.assertEqual(rows[0]["method"], "pra")
        self.assertAlmostEqual(rows[0]["frame_center_s"], 0.82)
        self.assertEqual(analysis["frame_samples"], 640)
        self.assertTrue(all(not row["energy_gate"] for row in rows if row["frame_center_s"] < 0.9))
        active = [row for row in rows if 1.1 < row["frame_center_s"] < 1.5]
        self.assertTrue(all(row["energy_gate"] for row in active))
        self.assertLessEqual(
            np.median([abs((row["estimated_deg"] - 58 + 180) % 360 - 180) for row in active]), 2
        )
        self.assertTrue(
            np.array_equal(grid[np.argmax(maps, axis=1)], [row["estimated_deg"] for row in rows])
        )
        self.assertNotIn("truth_deg", rows[0])
        self.assertNotIn("error_deg", rows[0])
        self.assertNotIn("mae_deg", summary)

    def test_mic_label_coordinates_and_provisional_channel_map_are_explicit(self):
        self.assertTrue(np.allclose(self.geometry.xyz_m[0], [-0.063, 0.021, 0]))
        self.assertTrue(np.allclose(self.geometry.xyz_m[7], [0.063, 0.063, 0]))
        metadata = dict(
            name="test",
            xyz_m=self.geometry.xyz_m.tolist(),
            usb_channels_one_based=list(range(1, 17)),
            evidence_status="provisional",
            evidence="Physical MIC coordinates only; USB correspondence unverified",
        )
        with tempfile.TemporaryDirectory() as temporary:
            file = Path(temporary) / "geometry.json"
            file.write_text(json.dumps(metadata))
            with self.assertRaisesRegex(ValueError, "provisional"):
                read_channel_geometry(file, 16)
            _, columns, _ = read_channel_geometry(file, 16, allow_provisional=True)
            self.assertEqual(columns.tolist(), list(range(16)))
            metadata["usb_channels_one_based"][1] = 1
            file.write_text(json.dumps(metadata))
            with self.assertRaisesRegex(ValueError, "distinct"):
                read_channel_geometry(file, 16, allow_provisional=True)

    def test_replay_rejects_csv_estimates_that_disagree_with_saved_maps(self):
        rows, scores, grid, _, analysis = self.result
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "manifest.json").write_text(
                json.dumps(dict(kind="recorded_bearing", analysis=analysis))
            )
            write_csv(folder / "frames.csv", rows)
            np.savez(folder / "maps.npz", grid_deg=grid, scores=scores)
            series = load_recorded_bearings(folder)
            self.assertEqual(len(series["time_s"]), len(rows))
            changed = [dict(row) for row in rows]
            changed[0]["estimated_deg"] = (changed[0]["estimated_deg"] + 2) % 360
            write_csv(folder / "frames.csv", changed)
            with self.assertRaisesRegex(ValueError, "inconsistent"):
                load_recorded_bearings(folder)


if __name__ == "__main__":
    unittest.main()
