"""Retained height inputs must be usable after deleting their original outputs session."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from bearing_estimation.io.files import sha256
from bearing_estimation.io.height_capture import load_height_dataset
from bearing_estimation.evaluation.height_capture import aggregate_heights


class HeightDatasetTests(unittest.TestCase):
    def fixture(self, root):
        root.mkdir()
        (root / "source.wav").write_bytes(b"canonical PCM fixture")
        (root / "geometry.json").write_text("{}")
        (root / "measurements.csv").write_text("take_id,measured_source_local_x_m\na,\n")
        conditions = []
        for repeat in (1, 2):
            for height in (0, 1):
                name = f"h{height}_r{repeat}"
                directory = root / "raw" / name
                directory.mkdir(parents=True)
                (directory / "recording.wav").write_bytes(name.encode())
                (directory / "report.json").write_text("{}")
                conditions.append(
                    dict(
                        id=name,
                        sequence=len(conditions) + 1,
                        repeat=repeat,
                        height_offset_m=height,
                        horizontal_distance_m=0.5,
                        nominal_azimuth_deg=30,
                        planned_source_local_xyz_m=[0.433, 0.25, height],
                        wav=f"raw/{name}/recording.wav",
                        capture_report=f"raw/{name}/report.json",
                    )
                )
        entries = [
            dict(path=str(p.relative_to(root)), bytes=p.stat().st_size, sha256=sha256(p))
            for p in root.rglob("*")
            if p.is_file()
        ]
        metadata = dict(
            schema_version=1,
            dataset_id="fixture",
            version="1",
            site_id="site",
            acquisition=dict(sample_rate_hz=48000, channels=16),
            room_dimensions_m=[3, 7, 2.5],
            geometry="geometry.json",
            stimulus=dict(wav="source.wav", content_interval_s=[2, 3]),
            height_study=dict(
                analysis=dict(method="pra", temporal_smoothing=False),
                planned_array_center_room_m=[1.5, 3.5, 0.45],
                planned_array_yaw_deg=90,
                measured_array_plane_height_m=0.45,
                actual_playback_volume=None,
                actual_phone_orientation=None,
                measurement_file="measurements.csv",
                original_capture_plan="outputs/deleted-session/capture_plan.json",
            ),
            conditions=conditions,
            files=entries,
        )
        (root / "dataset.json").write_text(json.dumps(metadata))
        return metadata

    def test_rebases_from_registered_files_without_historical_outputs_or_invented_measurements(
        self,
    ):
        with TemporaryDirectory() as temporary:
            root = Path(temporary) / "dataset"
            self.fixture(root)
            plan, _, measurement, result = load_height_dataset(root)
            self.assertEqual(result["integrity"], "passed")
            self.assertEqual(len(plan["takes"]), 4)
            self.assertTrue(
                all(Path(t["capture_directory"]).is_relative_to(root) for t in plan["takes"])
            )
            self.assertEqual(Path(plan["source_wav"]), root / "source.wav")
            self.assertIsNone(plan["actual_playback_volume"])
            self.assertIsNone(plan["actual_phone_orientation"])
            self.assertIn("a,\n", measurement.read_text())
            self.assertNotIn("deleted-session", json.dumps(plan))
            (root / "raw/h0_r1/recording.wav").write_bytes(b"changed original")
            with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                load_height_dataset(root)

    def test_missing_height_in_one_repeat_is_rejected(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary) / "dataset"
            metadata = self.fixture(root)
            metadata["conditions"].pop()
            (root / "dataset.json").write_text(json.dumps(metadata))
            with self.assertRaisesRegex(ValueError, "every height"):
                load_height_dataset(root)

    def test_height_aggregation_weights_takes_equally_and_pairs_repeat_baselines(self):
        rows = []
        for repeat, mean, frames in ((1, 10, 1000), (2, 30, 1)):
            for height in (0, 1):
                rows.append(
                    dict(
                        take_id=f"{repeat}_{height}",
                        repeat=repeat,
                        planned_height_offset_m=height,
                        active_frames=frames,
                        active_circular_mean_deg=mean if height else 0,
                        active_circular_std_deg=1,
                        adjacent_jump_over_15deg_count=0,
                    )
                )
        result = aggregate_heights(rows, 0)
        self.assertAlmostEqual(result[1]["equal_take_weight_mean_direction_deg"], 20)
        self.assertEqual(result[1]["independent_takes"], 2)
        self.assertEqual(result[1]["delta_mean_direction_min_deg"], 10)
        self.assertEqual(result[1]["delta_mean_direction_max_deg"], 30)


if __name__ == "__main__":
    unittest.main()
