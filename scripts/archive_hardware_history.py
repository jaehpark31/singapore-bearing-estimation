"""Group historical hardware outputs while retaining all legacy paths and file hashes."""

import argparse
import json
import os
from pathlib import Path
from bearing_estimation.io.files import sha256

FAMILIES = {
    "hardware_analysis": "signal_checks",
    "hardware_background": "background_links",
    "hardware_bearing": "handheld_bearings",
    "hardware_comparison": "fixed_pose_comparisons",
    "hardware_mapping": "channel_mapping",
    "hardware_measurements": "recording_links",
    "hardware_onboarding": "onboarding_links",
    "hardware_readiness": "device_readiness",
    "hardware_replay": "replays",
    "hardware_session": "session_history",
    "hardware_simulation": "simulations",
    "hardware_stimulus": "stimulus_links",
    "hardware_validation": "validation",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    project = Path.cwd().resolve()
    destination = args.destination.resolve()
    if not destination.is_relative_to(project / "outputs") or destination.exists():
        raise ValueError("choose a NEW directory inside outputs/")
    sources = [(project / "outputs" / old, destination / name) for old, name in FAMILIES.items()]
    if any(not source.is_dir() or source.is_symlink() for source, _ in sources):
        raise ValueError("every historical family must exist and not already be archived")
    destination.mkdir(parents=True)
    journal = dict(completed=False, moves=[])
    record = destination / "migration.json"
    for source, target in sources:
        links = {p.relative_to(source): p.resolve() for p in source.rglob("*") if p.is_symlink()}
        hashes = {
            str(p.relative_to(source)): sha256(p)
            for p in source.rglob("*")
            if p.is_file() and not p.is_symlink()
        }
        source.rename(target)
        for relative, resolved in links.items():
            link = target / relative
            link.unlink()
            link.symlink_to(
                os.path.relpath(resolved, link.parent), target_is_directory=resolved.is_dir()
            )
        source.symlink_to(os.path.relpath(target, source.parent), target_is_directory=True)
        for relative, expected in hashes.items():
            if sha256(target / relative) != expected:
                raise ValueError(f"archived file changed: {relative}")
        if not all((target / relative).exists() for relative in links):
            raise ValueError("broken migrated dataset link")
        journal["moves"].append(
            dict(
                old=str(source.relative_to(project)),
                new=str(target.relative_to(project)),
                preserved_files_sha256=hashes,
                dataset_links=len(links),
            )
        )
        record.write_text(json.dumps(journal, indent=2) + "\n")
    journal["completed"] = True
    record.write_text(json.dumps(journal, indent=2) + "\n")
    (destination / "README.md").write_text(
        "# Historical hardware runs · 2026-10-20\n\n"
        "Original run files and hashes retained. Raw acquisition folders now link to "
        "data/recorded/uma16_room_20261020/v1/raw/. Legacy outputs/hardware_* "
        "directories remain compatibility links. Current analysis is in outputs/dataset_analysis/.\n\n"
        + "\n".join(f"- [{name}]({name}/)" for name in FAMILIES.values())
        + "\n"
    )
    print(f"Archived {len(sources)} families; original hashes and compatibility paths verified.")


if __name__ == "__main__":
    main()
