"""Preservation, integrity and nullable truth for locally collected datasets."""

import json
from pathlib import Path
import tempfile
import unittest
import numpy as np

from bearing_estimation.io.recorded_dataset import (
    curate_recorded_dataset,
    verify_recorded_dataset,
    contained,
)
from bearing_estimation.evaluation.dataset_recording import (
    align_source,
    estimate_dataset_band,
    summarize_bearings,
)
from bearing_estimation.acoustics.measured import render_measured_room
from bearing_estimation.geometry.arrays import uma16_v2_mic_numbered
from bearing_estimation.experiments.dataset_analysis import _analyze_case, BANDS
from bearing_estimation.io.recordings import load_recorded_bearings


class RecordedDatasetTests(unittest.TestCase):
    def test_import_keeps_originals_without_links_and_detects_tampering(self):
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            source = project / "outputs" / "take"
            source.mkdir(parents=True)
            wav = b"unaltered original samples"
            (source / "recording.wav").write_bytes(wav)
            (source / "report.json").write_text("{}")
            (project / "geometry.json").write_text("{}")
            spec = dict(
                dataset_id="test",
                version="1",
                geometry_source="geometry.json",
                imports=[dict(source="outputs/take", destination="raw/take", role="recording")],
                conditions=[
                    dict(
                        id="c1", wav="raw/take/recording.wav", capture_report="raw/take/report.json"
                    )
                ],
            )
            root = project / "data/realworld/test/session"
            result = curate_recorded_dataset(spec, root, project)
            self.assertEqual(result["integrity"], "passed")
            self.assertFalse(source.is_symlink())
            self.assertEqual((source / "recording.wav").read_bytes(), wav)
            self.assertEqual((root / "raw/take/recording.wav").read_bytes(), wav)

            (root / "raw/take/recording.wav").write_bytes(b"changed recording samples")
            with self.assertRaisesRegex(ValueError, "mismatch|size-changed"):
                verify_recorded_dataset(root)

    def test_preflight_failure_does_not_move_source_and_path_escape_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            source = project / "outputs/take"
            source.mkdir(parents=True)
            (source / "recording.wav").write_bytes(b"audio")
            root = project / "data/realworld/test/session"
            with self.assertRaisesRegex(ValueError, "geometry"):
                curate_recorded_dataset(dict(geometry_source="missing.json"), root, project)
            self.assertFalse(source.is_symlink())
            self.assertTrue((source / "recording.wav").is_file())
            self.assertFalse(root.exists())
            with self.assertRaisesRegex(ValueError, "escapes"):
                contained(project, "../escape")
            root.mkdir(parents=True)
            (root / "dataset.json").write_text(
                json.dumps(dict(schema_version=1, conditions=[dict(id="../../outside")], files=[]))
            )
            with self.assertRaisesRegex(ValueError, "path separators"):
                verify_recorded_dataset(root)

    def test_bands_share_alignment_activity_and_corner_accuracy_stays_null(self):
        rate = 16000
        rng = np.random.default_rng(1729)
        reference = np.zeros(rate)
        reference[1600:7000] = rng.normal(scale=0.03, size=5400)
        reference[8500:11000] = rng.normal(scale=0.03, size=2500)
        geometry = uma16_v2_mic_numbered()
        angle = np.deg2rad(32)
        source = [2 + np.cos(angle), 3 + np.sin(angle), 0.45]
        audio, _ = render_measured_room(
            geometry, reference, rate, [4, 6, 2.5], [2, 3, 0.45], 0, source, 1.0, 0
        )
        audio = np.pad(audio, ((3200, 0), (0, 0)))
        alignment, _ = align_source(audio, reference, rate, [0.05, 0.8])
        broad, maps, grid = estimate_dataset_band(
            audio, reference, rate, geometry, alignment, (300, 4000)
        )
        narrow, _, _ = estimate_dataset_band(
            audio, reference, rate, geometry, alignment, (300, 2000)
        )
        self.assertEqual(
            [r["frame_center_s"] for r in broad], [r["frame_center_s"] for r in narrow]
        )
        self.assertEqual(
            [r["reference_active"] for r in broad], [r["reference_active"] for r in narrow]
        )
        np.testing.assert_array_equal(
            grid[np.argmax(maps, axis=1)], [r["estimated_deg"] for r in broad]
        )
        corner = summarize_bearings(broad, True, None)
        measured = summarize_bearings(broad, True, 32)
        self.assertIsNone(corner["measured_mae_deg"])
        self.assertIsNone(corner["measured_failure_over_15deg_fraction"])
        self.assertGreater(corner["nominal_deviation_mae_deg"], 25)
        self.assertLess(measured["measured_mae_deg"], 4)
        weak = summarize_bearings(broad, False, 32)
        self.assertIsNone(weak["measured_mae_deg"])
        with tempfile.TemporaryDirectory() as temporary:
            scene = dict(measured_bearing_deg=None, source_position_local_m=[1, 0, 0])
            metadata = dict(
                case_id="corner",
                reference_interval_s=[0.05, 0.8],
                label="test",
                source_recording="synthetic",
                source_recording_sha256="test",
                geometry=dict(evidence_status="confirmed"),
                dataset_id="test",
            )
            folder = Path(temporary) / "analysis"
            summaries, _ = _analyze_case(
                audio,
                reference,
                rate,
                geometry,
                scene,
                folder,
                {"broadband": BANDS["broadband"], "low": BANDS["low"]},
                metadata,
            )
            self.assertEqual(len(summaries), 2)
            loaded = load_recorded_bearings(folder / "300-4000Hz")
            self.assertEqual(loaded["display_mask"], "reference_activity")
            self.assertFalse(loaded["power_available"])
            self.assertIsNone(loaded["manifest"]["scene"]["measured_bearing_deg"])
            selected = Path(temporary) / "selected"
            _analyze_case(
                audio,
                reference,
                rate,
                geometry,
                scene,
                selected,
                {"selected": (300, 2000)},
                metadata,
            )
            loaded = load_recorded_bearings(selected / "300-2000Hz")
            self.assertEqual(loaded["manifest"]["analysis"]["band_hz"], [300, 2000])
            self.assertFalse((selected / "300-4000Hz").exists())
            np.testing.assert_array_equal(
                loaded["estimated_deg"], [r["estimated_deg"] for r in narrow]
            )


if __name__ == "__main__":
    unittest.main()
