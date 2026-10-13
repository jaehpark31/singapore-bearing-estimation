"""Deterministic speech selection and streaming file hashes."""

from __future__ import annotations
import glob
import hashlib
from pathlib import Path


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def speaker_id(path: Path) -> str:
    """Read LibriSpeech's filename speaker field; otherwise use a unique file ID."""
    first = path.stem.split("-")[0]
    return first if first.isdigit() else f"file:{path.stem}"


def select_speech(patterns: list[str], maximum: int) -> list[Path]:
    paths = sorted(
        {
            Path(found).resolve()
            for pattern in patterns
            for found in glob.glob(pattern, recursive=True)
            if Path(found).suffix.lower() in {".wav", ".flac"}
        }
    )
    chosen: list[Path] = []
    seen: set[str] = set()
    for path in paths:
        identity = speaker_id(path)
        if identity not in seen:
            chosen.append(path)
            seen.add(identity)
        if len(chosen) >= maximum:
            break
    if not chosen:
        raise ValueError("no WAV/FLAC speech matched --speech-glob")
    return chosen
