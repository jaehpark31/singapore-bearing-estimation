"""Paths inside a recorded dataset, never escaping its root."""

from pathlib import Path


def contained(root, relative):
    path = root / relative
    if Path(relative).is_absolute() or not path.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"dataset path escapes its root: {relative}")
    return path
