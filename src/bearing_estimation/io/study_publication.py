"""Lossless workspace relocation and descriptive, checksum-indexed study exports."""

import json
import os
import shutil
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


def verify_publication(root, allow_lfs_pointers=False):
    from .recorded_dataset import contained

    root = Path(root)
    manifest = json.loads((root / "publication_manifest.json").read_text())
    counts = dict(verified_bytes=0, lfs_pointer=0)
    for entry in manifest["files"]:
        kind = verify_identity(
            contained(root, entry["path"]), entry["sha256"], entry["bytes"], allow_lfs_pointers
        )
        counts[kind] += 1
    return dict(site_id=manifest["site_id"], files=len(manifest["files"]), **counts)


def relocate_tree(source, destination):
    """Keep legacy paths usable, including links inside a relocated archive."""
    source, destination = Path(source), Path(destination).resolve()
    if source.is_symlink():
        if source.resolve() == destination.resolve():
            return dict(source=str(source), destination=str(destination), status="already_moved")
        raise ValueError(f"unexpected source link: {source}")
    source = source.resolve()
    if not source.is_dir() or destination.exists():
        raise ValueError("relocation requires an existing source and a new destination")
    links = {p.relative_to(source): p.resolve() for p in source.rglob("*") if p.is_symlink()}
    hashes = {
        str(p.relative_to(source)): sha256(p)
        for p in source.rglob("*")
        if p.is_file() and not p.is_symlink()
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    source.rename(destination)
    for relative, target in links.items():
        new_link = destination / relative
        new_link.unlink()
        # A link into the moved tree must move with it.
        if target.is_relative_to(source.resolve()):
            target = destination / target.relative_to(source.resolve())
        new_link.symlink_to(
            os.path.relpath(target, new_link.parent), target_is_directory=target.is_dir()
        )
    source.symlink_to(os.path.relpath(destination, source.parent), target_is_directory=True)
    for relative, expected in hashes.items():
        if sha256(destination / relative) != expected:
            raise ValueError(f"file changed during relocation: {relative}")
    if any(not (destination / p).exists() for p in links):
        raise ValueError("relocation left a broken link")
    return dict(source=str(source), destination=str(destination), files_verified=len(hashes))


def export_study(layout, project, output):
    """Copy registered evidence only; retain original file hashes and provenance."""
    project, output = Path(project), Path(output)
    if output.exists():
        raise ValueError("publication output already exists")
    output.mkdir(parents=True)
    entries = []
    for selection in layout["publication_sources"]:
        source = project / selection["source"]
        destination = output / selection["destination"]
        paths = (
            [source] if source.is_file() else sorted(p for p in source.rglob("*") if p.is_file())
        )
        if not source.exists() or not paths:
            raise ValueError(f"missing publication evidence: {source}")
        for path in paths:
            relative = Path(path.name) if source.is_file() else path.relative_to(source)
            target = destination if source.is_file() else destination / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                raise ValueError(f"duplicate publication target: {target}")
            shutil.copy2(path, target)
            digest = sha256(path)
            if sha256(target) != digest:
                raise ValueError(f"export changed source: {path}")
            entries.append(
                dict(
                    path=str(target.relative_to(output)),
                    source=str(path.relative_to(project)),
                    sha256=digest,
                    bytes=target.stat().st_size,
                )
            )
    manifest = dict(
        schema_version=1,
        site_id=layout["site_id"],
        capture_date=layout["capture_date"],
        analysis_date=layout["analysis_date"],
        dataset_id=layout["dataset_id"],
        dataset_root=layout["dataset_root"],
        dataset_manifest_sha256=sha256(project / layout["dataset_root"] / "dataset.json"),
        files=entries,
        scope="Original numerical evidence, renamed copies only. Corner exact truth unavailable; simulations do not model acrylic obstacles.",
    )
    (output / "publication_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (output / "SHA256SUMS").write_text("".join(f"{e['sha256']}  {e['path']}\n" for e in entries))
    return manifest
