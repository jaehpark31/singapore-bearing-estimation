"""Fixed replay must preserve measured evidence and reject scoring old unlinked takes."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
import numpy as np
from bearing_estimation.experiments.fixed_comparison import run
from bearing_estimation.io.recordings import load_recorded_bearings
from bearing_estimation.io.tables import write_csv


class FixedReplayTests(unittest.TestCase):
    def test_noiseless_fixed_replay_keeps_source_mask_and_rejects_false_truth(self):
        with TemporaryDirectory() as temporary:
            folder = Path(temporary)
            manifest = dict(
                kind="fixed_bearing",
                analysis=dict(interval_s=[0, 1]),
                scene=dict(measured_bearing_deg=0),
                geometry=dict(evidence_status="confirmed"),
            )
            rows = [
                dict(
                    frame_center_s=0.02,
                    estimated_deg=0,
                    truth_deg=0,
                    reference_active=True,
                    band_power_contrast_db=None,
                )
            ]
            (folder / "manifest.json").write_text(json.dumps(manifest))
            write_csv(folder / "frames.csv", rows)
            np.savez(
                folder / "maps.npz", grid_deg=np.array([0.0, 90.0]), scores=np.array([[1.0, 0.0]])
            )
            loaded = load_recorded_bearings(folder)
            self.assertFalse(loaded["power_available"])
            self.assertEqual(loaded["display_mask"], "reference_activity")
            self.assertEqual(loaded["energy_gate"].tolist(), [True])
            rows[0]["truth_deg"] = 45
            write_csv(folder / "frames.csv", rows)
            with self.assertRaisesRegex(ValueError, "truth disagrees"):
                load_recorded_bearings(folder)

    def test_unlinked_old_recording_cannot_be_scored_using_new_measured_pose(self):
        with TemporaryDirectory() as temporary:
            record = Path(temporary) / "measurements.json"
            record.write_text(
                json.dumps(
                    dict(
                        planned_captures=dict(
                            playback=dict(directory="outputs/new_measured_take"),
                            background=dict(directory="outputs/new_background"),
                        )
                    )
                )
            )
            args = SimpleNamespace(
                measurement_record=record,
                real_wav=Path("outputs/old_unmeasured/recording.wav"),
                background_wav=Path("outputs/new_background/recording.wav"),
            )
            with self.assertRaisesRegex(ValueError, "explicitly linked"):
                run(args)


if __name__ == "__main__":
    unittest.main()
