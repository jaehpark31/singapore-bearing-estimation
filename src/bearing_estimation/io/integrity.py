"""Checksums for actual files and intentionally unfetched Git LFS pointers."""

import json
from datetime import datetime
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


def index_analysis(output, dataset):
    """Index the same result folder used by calculation, review and sharing."""
    from .analysis_layout import NAMES

    output, dataset = Path(output), Path(dataset)
    metadata = json.loads((dataset / "dataset.json").read_text())
    summary = json.loads((output / NAMES["summary"]).read_text())
    location = dataset / "location.json"
    site = (
        json.loads(location.read_text())["site_id"]
        if location.is_file()
        else metadata.get("site_id")
    )
    entries = [
        dict(path=str(p.relative_to(output)), bytes=p.stat().st_size, sha256=sha256(p))
        for p in sorted(output.rglob("*"))
        if p.is_file() and p.name != "analysis_manifest.json"
    ]
    manifest = dict(
        schema_version=1,
        kind="recorded_dataset_analysis",
        site_id=site,
        capture_date=metadata.get("collection_date_kst"),
        analysis_date=summary.get("analysis_date", datetime.now().astimezone().date().isoformat()),
        analysis_task=summary.get("analysis_task"),
        analysis_purpose=summary.get("analysis_purpose"),
        dataset_id=metadata["dataset_id"],
        dataset_version=metadata.get("version"),
        dataset_root=str(dataset),
        dataset_manifest_sha256=sha256(dataset / "dataset.json"),
        files=entries,
    )
    (output / "analysis_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def verify_analysis(root, allow_lfs_pointers=False):
    from .recorded_dataset import contained

    root = Path(root)
    manifest = json.loads((root / "analysis_manifest.json").read_text())
    dataset = Path(manifest["dataset_root"])
    if sha256(dataset / "dataset.json") != manifest["dataset_manifest_sha256"]:
        raise ValueError("analysis refers to a different dataset manifest")
    data = json.loads((dataset / "dataset.json").read_text())
    if data["dataset_id"] != manifest["dataset_id"]:
        raise ValueError("analysis and dataset IDs disagree")
    counts = dict(verified_bytes=0, lfs_pointer=0)
    for entry in manifest["files"]:
        kind = verify_identity(
            contained(root, entry["path"]), entry["sha256"], entry["bytes"], allow_lfs_pointers
        )
        counts[kind] += 1
    from .analysis_layout import NAMES

    sources = {
        "dataset_root": {e["path"]: e["sha256"] for e in data.get("files", [])},
        "analysis_root": {e["path"]: e["sha256"] for e in manifest["files"]},
    }
    for path in root.rglob(NAMES["metadata"]):
        metadata = json.loads(path.read_text())
        if metadata.get("dataset_root") != manifest["dataset_root"]:
            raise ValueError(f"bearing metadata refers to a different dataset root: {path}")
        expected = sources.get(metadata.get("source_recording_base"), {}).get(
            metadata["source_recording"]
        )
        if expected != metadata["source_recording_sha256"]:
            raise ValueError(f"bearing metadata has an unregistered source: {path}")
    return dict(site_id=manifest["site_id"], files=len(manifest["files"]), **counts)
