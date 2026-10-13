"""Verify or restore the exact, attributed 24-utterance LibriSpeech fixture."""

from __future__ import annotations
import hashlib
import json
import shutil
import tarfile
from pathlib import Path
import soundfile
from .files import sha256


def verify_data(root: Path):
    manifest = json.loads((root / "manifest.json").read_text())
    speakers = set()
    for row in manifest["utterances"]:
        path = root.parent / row["path"]
        if not path.is_file() or sha256(path) != row["sha256"]:
            raise ValueError(f"Missing or changed utterance {row['utterance_id']}")
        info = soundfile.info(path)
        if info.samplerate != row["sample_rate_hz"] or info.channels != row["channels"]:
            raise ValueError(f"Audio format mismatch: {path.name}")
        speakers.add(row["speaker_id"])
    return {
        "status": "passed",
        "utterances": len(manifest["utterances"]),
        "speakers": len(speakers),
        "dataset": manifest["dataset"],
    }


def restore_data(root: Path, archive: Path):
    """Extract only pinned regular members after checking the archive MD5."""
    manifest = json.loads((root / "manifest.json").read_text())
    digest = hashlib.md5()
    with archive.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    if digest.hexdigest() != manifest["archive_md5"]:
        raise ValueError("Archive MD5 does not match the pinned dev-clean archive")
    requested = {row["source_member"]: row for row in manifest["utterances"]}
    found = set()
    with tarfile.open(archive, "r:gz") as source:
        for member in source:
            if member.name not in requested:
                continue
            if not member.isfile():
                raise ValueError(f"Not a regular archive file: {member.name}")
            row = requested[member.name]
            path = root.parent / row["path"]
            if not path.resolve().is_relative_to(root.resolve()):
                raise ValueError("Manifest destination escapes the dataset directory")
            path.parent.mkdir(parents=True, exist_ok=True)
            with source.extractfile(member) as stream, path.open("wb") as output:
                shutil.copyfileobj(stream, output)
            found.add(member.name)
    if found != requested.keys():
        raise ValueError("Archive did not contain every pinned utterance")
    return verify_data(root)
