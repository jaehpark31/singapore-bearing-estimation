"""Naming migrations preserve source evidence and LFS pointers never masquerade as audio."""

import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bearing_estimation.io.study_publication import relocate_tree, verify_identity


class StudyPublicationTests(unittest.TestCase):
    def test_moved_tree_and_internal_external_links_keep_original_bytes(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            original = root / "old"
            original.mkdir()
            (original / "data").write_bytes(b"original samples")
            (original / "internal").symlink_to("data")
            (root / "external-data").write_bytes(b"separate evidence")
            (original / "external").symlink_to("../external-data")
            target = root / "clear-name" / "2026-10-20"
            relocate_tree(original, target)
            self.assertTrue(original.is_symlink())
            self.assertEqual((original / "data").read_bytes(), b"original samples")
            self.assertEqual((target / "internal").read_bytes(), b"original samples")
            self.assertEqual((target / "external").read_bytes(), b"separate evidence")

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
