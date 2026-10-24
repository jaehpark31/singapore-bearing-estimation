"""Versioned local recording datasets, byte-preserving migration and integrity checks."""

import json
import os
import re
import shutil
from pathlib import Path

from .files import sha256


def contained(root, relative):
    path = root / relative
    if Path(relative).is_absolute() or not path.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"dataset path escapes its root: {relative}")
    return path


def verify_recorded_dataset(root):
    root = Path(root)
    manifest = json.loads((root / "dataset.json").read_text())
    if manifest.get("schema_version") != 1:
        raise ValueError("unsupported recording dataset schema")
    conditions = manifest["conditions"]
    ids = [item["id"] for item in conditions]
    if any(not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", identifier) for identifier in ids):
        raise ValueError("condition IDs must be simple names without path separators")
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate condition IDs")
    entries = manifest["files"]
    if len({item["path"] for item in entries}) != len(entries):
        raise ValueError("duplicate dataset file paths")
    for item in entries:
        path = contained(root, item["path"])
        if not path.is_file() or path.stat().st_size != item["bytes"]:
            raise ValueError(f"missing or size-changed dataset file: {item['path']}")
        if sha256(path) != item["sha256"]:
            raise ValueError(f"dataset checksum mismatch: {item['path']}")
    indexed = {item["path"] for item in entries}
    for condition in conditions:
        for key in ("wav", "capture_report"):
            if condition[key] not in indexed:
                raise ValueError(f"unregistered {key} for {condition['id']}")
    return dict(
        dataset_id=manifest["dataset_id"],
        version=manifest["version"],
        conditions=len(conditions),
        files=len(entries),
        integrity="passed",
    )


def curate_recorded_dataset(spec, root, project):
    """Move source folders intact; leave relative compatibility links at old locations.

    Preflight every source/target before moving anything. A journal is updated after
    each move, so an interrupted migration can be inspected without losing origins.
    The spec and expected hashes are recorded before any move.
    """
    project, root = Path(project).resolve(), Path(root).resolve()
    if not root.is_relative_to(project / "data" / "recorded") or root.exists():
        raise ValueError("dataset must be a NEW directory under data/recorded/")
    geometry = contained(project, spec["geometry_source"])
    if not geometry.is_file():
        raise ValueError("confirmed geometry source is missing")
    entries, seen_sources, seen_targets = [], [], []
    for group in spec["imports"]:
        source = contained(project, group["source"])
        target = contained(root, group["destination"])
        if not source.is_dir() or source.is_symlink():
            raise ValueError(f"source must be an unmigrated directory: {source}")
        if any(
            source == p or source.is_relative_to(p) or p.is_relative_to(source)
            for p in seen_sources
        ):
            raise ValueError("overlapping migration sources")
        if any(
            target == p or target.is_relative_to(p) or p.is_relative_to(target)
            for p in seen_targets
        ):
            raise ValueError("overlapping migration destinations")
        seen_sources.append(source)
        seen_targets.append(target)
        for path in sorted(source.rglob("*")):
            if path.is_symlink():
                raise ValueError("source folders must not contain symbolic links")
            if path.is_file():
                entries.append(
                    dict(
                        path=str(target.relative_to(root) / path.relative_to(source)),
                        original_path=str(path.relative_to(project)),
                        role=group["role"],
                        bytes=path.stat().st_size,
                        sha256=sha256(path),
                    )
                )
    root.mkdir(parents=True)
    (root / "provenance").mkdir()
    journal = dict(spec=spec, moves=[], completed=False)
    journal_path = root / "provenance" / "migration.json"

    def checkpoint():
        journal_path.write_text(json.dumps(journal, indent=2, ensure_ascii=False) + "\n")

    checkpoint()
    for group, source, target in zip(spec["imports"], seen_sources, seen_targets):
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(source), str(target))
        source.symlink_to(os.path.relpath(target, source.parent), target_is_directory=True)
        journal["moves"].append(
            dict(old=str(source.relative_to(project)), new=str(target.relative_to(project)))
        )
        checkpoint()
    # Small geometry metadata is copied unchanged; old analysis provenance remains valid.
    target_geometry = root / "calibration" / "geometry.json"
    target_geometry.parent.mkdir()
    shutil.copy2(geometry, target_geometry)
    entries.append(
        dict(
            path="calibration/geometry.json",
            original_path=spec["geometry_source"],
            role="confirmed_channel_geometry",
            bytes=geometry.stat().st_size,
            sha256=sha256(geometry),
        )
    )
    manifest = {
        key: value for key, value in spec.items() if key not in {"imports", "geometry_source"}
    }
    manifest.update(schema_version=1, geometry="calibration/geometry.json", files=entries)
    (root / "dataset.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    (root / "checksums.sha256").write_text(
        "".join(f"{item['sha256']}  {item['path']}\n" for item in entries)
    )
    result = verify_recorded_dataset(root)
    journal["completed"] = True
    checkpoint()
    return result
