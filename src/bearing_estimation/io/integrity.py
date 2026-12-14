"""Checksums for actual files and intentionally unfetched Git LFS pointers."""

from pathlib import Path
from .files import sha256


def verify_identity(path, expected_sha256, expected_bytes, allow_lfs_pointers=False):
    """Validate downloaded bytes, or the exact content identity of an LFS pointer."""
    path = Path(path)
    if not path.is_file():
        raise ValueError(f"missing file: {path}")
    if path.stat().st_size < 1024:
        content = path.read_bytes()
        if content.startswith(b"version https://git-lfs.github.com/spec/v1\n"):
            lines = content.decode("ascii").splitlines()
            identity = dict(line.split(" ", 1) for line in lines)
            if identity.get("oid") != "sha256:" + expected_sha256 or identity.get("size") != str(
                expected_bytes
            ):
                raise ValueError(f"LFS pointer identity mismatch: {path}")
            if not allow_lfs_pointers:
                raise ValueError(f"Git LFS content not downloaded: {path}. Run git lfs pull first.")
            return "lfs_pointer"
    if path.stat().st_size != expected_bytes or sha256(path) != expected_sha256:
        raise ValueError(f"checksum mismatch or size-changed file: {path}")
    return "verified_bytes"
