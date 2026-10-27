"""Physical/input integrity checks beyond a syntax or packaging smoke test."""

from pathlib import Path
import hashlib
import json
import tarfile
import tempfile
import unittest
import numpy as np
from bearing_estimation.acoustics.shoebox import render_shared_shoebox
from bearing_estimation.audio.waveforms import load_mono
from bearing_estimation.estimators.api import FrameEstimator
from bearing_estimation.geometry.arrays import uma16_v2_documented, uma8_proxy
from bearing_estimation.evaluation.compare import compare_csv
from bearing_estimation.io.tables import write_csv
from bearing_estimation.io.dataset import restore_data
from bearing_estimation.visualization.style import break_wrap


class PipelineTests(unittest.TestCase):
    def test_real_speech_rir_and_all_estimator_contracts(self):
        fixture = Path(__file__).parents[1] / "data/simulation/librispeech_dev_clean_subset/audio"
        speech = load_mono(sorted(fixture.glob("**/*.flac"))[0], 48000)[:96000]
        geometries = [uma16_v2_documented(), uma8_proxy(36, seed=17)]
        rendered, _ = render_shared_shoebox(
            geometries, speech, (6, 5, 3), 0.7, 0, 30, 0, 1, 1.2, 48000
        )
        starts = np.arange(0, len(speech) - 1920, 960)
        index = int(np.argmax([np.mean(speech[s : s + 1920] ** 2) for s in starts]))
        for geometry in geometries:
            frame = rendered[geometry.name][:, starts[index] : starts[index] + 1920]
            for method in ("baseline", "pra", "mel_hard", "mel_soft"):
                result = FrameEstimator(geometry, method).predict(frame)
                self.assertEqual(result.raw_scores.shape, (180,))
                self.assertTrue(np.isfinite(result.raw_scores).all())
                self.assertEqual(result.azimuth_deg, result.grid_deg[np.argmax(result.raw_scores)])
                self.assertLessEqual(abs((result.azimuth_deg - 30 + 180) % 360 - 180), 4)

    def test_comparison_does_not_hide_missing_or_duplicate_cases(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            expected = [
                dict(frame_index=0, estimated_deg=30),
                dict(frame_index=1, estimated_deg=32),
            ]
            write_csv(folder / "expected.csv", expected)
            write_csv(folder / "actual.csv", expected[:1])
            with self.assertRaises(ValueError):
                compare_csv(folder / "expected.csv", folder / "actual.csv")
            result = compare_csv(folder / "expected.csv", folder / "actual.csv", allow_subset=True)
            self.assertEqual(result["compared_records"], 1)
            write_csv(folder / "actual.csv", expected[:1] * 2)
            with self.assertRaises(ValueError):
                compare_csv(folder / "expected.csv", folder / "actual.csv", allow_subset=True)

    def test_visual_wrap_does_not_draw_false_full_circle(self):
        values = break_wrap([355, 359, 1, 5])
        self.assertTrue(np.isnan(values[2]))
        self.assertEqual(values[3], 5)

    def test_nonfinite_frame_and_single_candidate_are_rejected(self):
        geometry = uma8_proxy(36)
        with self.assertRaises(ValueError):
            FrameEstimator(geometry, grid_deg=360)
        for method in ("baseline", "pra", "mel_hard", "mel_soft"):
            with self.assertRaises(ValueError):
                FrameEstimator(geometry, method).predict(np.full((7, 1920), np.nan))

    def test_restoration_preserves_all_pinned_audio_and_rejects_changed_archive(self):
        fixture = Path(__file__).parents[1] / "data/simulation/librispeech_dev_clean_subset"
        manifest = json.loads((fixture / "manifest.json").read_text())
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            archive = base / "fixture.tar.gz"
            with tarfile.open(archive, "w:gz") as output:
                for row in manifest["utterances"]:
                    output.add(fixture.parent / row["path"], arcname=row["source_member"])
            # A small test archive exercises restoration without a full corpus download.
            manifest["archive_md5"] = hashlib.md5(archive.read_bytes()).hexdigest()
            destination = base / fixture.name
            destination.mkdir()
            (destination / "manifest.json").write_text(json.dumps(manifest))
            report = restore_data(destination, archive)
            self.assertEqual((report["utterances"], report["speakers"]), (24, 8))
            with archive.open("ab") as output:
                output.write(b"changed archive")
            with self.assertRaises(ValueError):
                restore_data(destination, archive)


if __name__ == "__main__":
    unittest.main()
