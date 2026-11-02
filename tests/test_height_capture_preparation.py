"""Capture handoff must work from tracked inputs and preserve existing sessions."""

import csv
import hashlib
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
prepare_session = runpy.run_path(str(ROOT / "scripts/prepare_height_capture.py"))["prepare_session"]


class HeightCapturePreparationTests(unittest.TestCase):
    def fixture(self, root):
        (root / "pyproject.toml").write_text("")
        plan = json.loads((ROOT / "configs/height_capture_plan.json").read_text())
        for key, digest in (("source_wav", "source_sha256"), ("geometry_file", "geometry_sha256")):
            name = key + ".fixture"
            (root / name).write_bytes(key.encode())
            plan[key] = name
            plan[digest] = hashlib.sha256(key.encode()).hexdigest()
        config = root / "config.json"
        config.write_text(json.dumps(plan))
        return config

    def test_fresh_session_has_blank_measurements_and_shell_quoted_new_paths(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = self.fixture(root)
            with patch("pathlib.Path.cwd", return_value=root):
                output = prepare_session(
                    root / "outputs/height-realworld/session one", config, "UMA16 v2"
                )
                with (output / "measurements.csv").open() as stream:
                    rows = list(csv.DictReader(stream))
                self.assertEqual(len(rows), 9)
                self.assertTrue(all(r["recording_status"] == "not_recorded" for r in rows))
                self.assertTrue(all(r["measured_source_local_x_m"] == "" for r in rows))
                self.assertFalse((output / "captures").exists())
                self.assertIn("'UMA16 v2'", (output / "capture_commands.sh").read_text())
                before = (output / "capture_plan.json").read_bytes()
                with self.assertRaisesRegex(ValueError, "already exists"):
                    prepare_session(output, config)
                self.assertEqual((output / "capture_plan.json").read_bytes(), before)

    def test_wrong_source_and_output_outside_outputs_fail_before_creating_session(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = self.fixture(root)
            with patch("pathlib.Path.cwd", return_value=root):
                with self.assertRaisesRegex(ValueError, "outputs/"):
                    prepare_session(root / "data/session", config)
                (root / "source_wav.fixture").write_bytes(b"different playback")
                with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                    prepare_session(root / "outputs/capture/new", config)
                self.assertFalse((root / "outputs").exists())


if __name__ == "__main__":
    unittest.main()
