"""Portable run records and code/input identity, without private host paths."""

from __future__ import annotations
import importlib.metadata
import json
import platform
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from .files import sha256


def package_code_hashes() -> dict[str, str]:
    root = Path(__file__).resolve().parents[1]
    return {str(p.relative_to(root)): sha256(p) for p in sorted(root.rglob("*.py"))}


def portable(value, root: Path):
    if isinstance(value, dict):
        return {portable(str(k), root): portable(v, root) for (k, v) in value.items()}
    if isinstance(value, (list, tuple)):
        return [portable(v, root) for v in value]
    if isinstance(value, Path):
        value = str(value)
    if isinstance(value, str):
        value = value.replace(str(root.resolve()) + "/", "")
        if value.startswith("/"):
            return Path(value).name
    return value


def capture_identity(root: Path) -> dict:
    """Capture code identity before computation, including an uncommitted edit flag."""
    try:
        commit = subprocess.check_output(
            ["git", "-C", str(root), "rev-parse", "HEAD"], stderr=subprocess.DEVNULL, text=True
        ).strip()
        dirty = bool(
            subprocess.check_output(
                ["git", "-C", str(root), "status", "--porcelain"],
                stderr=subprocess.DEVNULL,
                text=True,
            ).strip()
        )
    except (OSError, subprocess.CalledProcessError):
        commit, dirty = None, None
    return dict(commit=commit, working_tree_dirty=dirty, code_sha256=package_code_hashes())


def finalize_run(output: Path, root: Path, options: dict, identity=None) -> None:
    """Attach provenance and rewrite recorded paths, never input data."""
    output = Path(output)
    identity = identity or capture_identity(root)
    from .tables import read_csv, write_csv

    for file in output.rglob("*.csv"):
        rows = read_csv(file)
        if rows:
            write_csv(file, [portable(row, root) for row in rows])
    for file in output.rglob("*.json"):
        file.write_text(json.dumps(portable(json.loads(file.read_text()), root), indent=2) + "\n")
    versions = {"python": platform.python_version()}
    for name in ("numpy", "scipy", "pyroomacoustics", "soundfile", "matplotlib", "pillow"):
        versions[name] = importlib.metadata.version(name)
    run = {
        "schema_version": 1,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        **identity,
        "code_changed_during_run": identity["code_sha256"] != package_code_hashes(),
        "options": portable({k: v for (k, v) in options.items() if k != "handler"}, root),
        "versions": versions,
        "artifacts_sha256": {
            str(p.relative_to(output)): sha256(p)
            for p in sorted(output.rglob("*"))
            if p.is_file() and p.name != "run.json"
        },
        "timing_note": "Estimator/setup times are host-specific; excluded from equality checks.",
    }
    (output / "run.json").write_text(json.dumps(run, indent=2) + "\n")
    if options.get("command") == "analyze-recorded-dataset":
        from .integrity import index_analysis

        index_analysis(output, options["dataset"])
