"""Capture output paths must identify each take and preserve earlier recordings."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import runpy
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import numpy as np

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/record_microphone.py"


class RecordingOutputTests(unittest.TestCase):
    def setUp(self):
        self.capture_calls = []

        def capture(frames, **options):
            self.capture_calls.append((frames, options))
            return np.full((frames, options["channels"]), 0.125, dtype=np.float32)

        self.backend = SimpleNamespace(
            query_devices=lambda: [{"name": "SIMULATED ARRAY", "max_input_channels": 2}],
            check_input_settings=lambda **kwargs: None,
            rec=capture,
            wait=lambda: None,
            get_status=lambda: "",
            stop=lambda: None,
        )

    def invoke(self, output):
        argv = [
            str(SCRIPT),
            "--device",
            "SIMULATED",
            "--channels",
            "2",
            "--seconds",
            "0.02",
            "--countdown",
            "0",
            "--playback",
            "--output",
            str(output),
        ]
        console = StringIO()
        with (
            patch.object(sys, "argv", argv),
            patch.dict(sys.modules, {"sounddevice": self.backend, "matplotlib": None}),
            redirect_stdout(console),
            redirect_stderr(StringIO()),
        ):
            runpy.run_path(str(SCRIPT), run_name="__main__")
        return console.getvalue()

    def test_each_printed_path_and_report_belong_to_its_current_take(self):
        with tempfile.TemporaryDirectory() as temporary:
            with patch("pathlib.Path.cwd", return_value=Path(temporary)):
                for name in ("front-001", "front-left-45deg-001"):
                    output = (Path(temporary) / "outputs/hardware_onboarding" / name).resolve()
                    console = self.invoke(output)
                    report = json.loads((output / "report.json").read_text())
                    self.assertIn(f"Saved: {output / 'recording.wav'}", console)
                    self.assertIn(f"Listen: {output / 'preview_mono_normalized.wav'}", console)
                    self.assertIn("Started (KST, UTC+09:00):", console)
                    self.assertEqual(report["run_id"], name)
                    self.assertEqual(
                        report["output_directory"], f"outputs/hardware_onboarding/{name}"
                    )
                    self.assertTrue(report["host_capture_request_kst"].endswith("+09:00"))
                    self.assertTrue((output / "recording.wav").exists())
                self.assertEqual(len(self.capture_calls), 2)

    def test_existing_output_and_paths_outside_outputs_are_rejected_before_capture(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "outputs/hardware_onboarding/keep-001"
            output.mkdir(parents=True)
            original = output / "recording.wav"
            original.write_bytes(b"preserve the previous take")
            with patch("pathlib.Path.cwd", return_value=Path(temporary)):
                for invalid in (output, Path(temporary) / "elsewhere/new-run"):
                    with self.subTest(path=invalid):
                        with self.assertRaises(SystemExit) as caught:
                            self.invoke(invalid)
                        self.assertEqual(caught.exception.code, 2)
            self.assertEqual(original.read_bytes(), b"preserve the previous take")
            self.assertFalse(self.capture_calls)


if __name__ == "__main__":
    unittest.main()
