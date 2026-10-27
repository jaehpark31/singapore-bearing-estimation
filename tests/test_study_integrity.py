"""Git LFS pointers never masquerade as downloaded audio."""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bearing_estimation.io.integrity import verify_identity, index_analysis, verify_analysis
from bearing_estimation.io.study_layout import NAMES


class StudyIntegrityTests(unittest.TestCase):
    def test_retained_analysis_index_detects_changed_evidence(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            dataset, analysis = root / "dataset", root / "analysis"
            dataset.mkdir()
            analysis.mkdir()
            (dataset / "dataset.json").write_text(
                json.dumps(dict(dataset_id="test", collection_date_kst="2026-10-20"))
            )
            (analysis / NAMES["summary"]).write_text(json.dumps(dict(analysis_date="2026-10-24")))
            (analysis / NAMES["metrics"]).write_text("condition,value\na,2.3\n")
            manifest = index_analysis(analysis, dataset)
            self.assertEqual(manifest["analysis_date"], "2026-10-24")
            self.assertEqual(verify_analysis(analysis)["files"], 2)
            (analysis / NAMES["metrics"]).write_text("condition,value\na,5.0\n")
            with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                verify_analysis(analysis)

    def test_pointer_identity_is_checked_and_actual_download_required_for_analysis(self):
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "recording.wav"
            samples = b"original audio samples"
            digest = hashlib.sha256(samples).hexdigest()
            path.write_text(
                f"version https://git-lfs.github.com/spec/v1\noid sha256:{digest}\nsize {len(samples)}\n"
            )
            self.assertEqual(verify_identity(path, digest, len(samples), True), "lfs_pointer")
            with self.assertRaisesRegex(ValueError, "git lfs pull"):
                verify_identity(path, digest, len(samples))
            with self.assertRaisesRegex(ValueError, "identity mismatch"):
                verify_identity(path, digest, len(samples) + 1, True)
            path.write_bytes(samples)
            self.assertEqual(verify_identity(path, digest, len(samples)), "verified_bytes")


if __name__ == "__main__":
    unittest.main()
