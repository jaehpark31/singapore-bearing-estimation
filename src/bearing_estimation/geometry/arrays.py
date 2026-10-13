"""Physical array models, with explicit evidence status."""

from __future__ import annotations
from dataclasses import dataclass
import numpy as np


@dataclass(frozen=True)
class Geometry:
    name: str
    xyz_m: np.ndarray
    evidence: str
    description: str

    def __post_init__(self) -> None:
        xyz = np.asarray(self.xyz_m, dtype=np.float64)
        if xyz.ndim != 2 or xyz.shape[1] != 3 or xyz.shape[0] < 2:
            raise ValueError("xyz_m must have shape [at least 2 microphones, 3]")
        if not np.isfinite(xyz).all() or not np.allclose(xyz.mean(axis=0), 0):
            raise ValueError("array coordinates must be finite and centered")
        xyz.setflags(write=False)
        object.__setattr__(self, "xyz_m", xyz)

    @property
    def channels(self) -> int:
        return self.xyz_m.shape[0]

    @property
    def aperture_m(self) -> float:
        return float(np.linalg.norm(self.xyz_m[:, None] - self.xyz_m[None, :], axis=2).max())


def uma16_v2_documented() -> Geometry:
    """Documented 4x4, 42 mm grid; channel index is geometric only."""
    axis = (np.arange(4, dtype=np.float64) - 1.5) * 0.042
    (x, y) = np.meshgrid(axis, axis)
    xyz = np.column_stack((x.ravel(), y.ravel(), np.zeros(16)))
    return Geometry(
        "uma16_v2_42mm_grid",
        xyz,
        "manufacturer-documented geometry",
        "UMA-16 v2 4x4 planar grid, 42 mm spacing; USB channel map not represented",
    )


def uma8_proxy(
    radius_mm: float, rotation_deg: float = 0.0, angular_jitter_deg: float = 0.0, seed: int = 0
) -> Geometry:
    """Seven equally spaced perimeter mics; NOT exact product CAD."""
    if not 10 <= radius_mm <= 44:
        raise ValueError("assumed ring radius must be between 10 and 44 mm")
    if angular_jitter_deg < 0 or angular_jitter_deg > 20:
        raise ValueError("angular_jitter_deg must be within [0, 20]")
    rng = np.random.default_rng(seed)
    angle_error = rng.normal(0, angular_jitter_deg, size=7)
    angles = np.deg2rad(rotation_deg + np.arange(7) * (360 / 7) + angle_error)
    ring = np.column_stack(
        (radius_mm / 1000 * np.cos(angles), radius_mm / 1000 * np.sin(angles), np.zeros(7))
    )
    ring -= ring.mean(axis=0, keepdims=True)
    return Geometry(
        f"uma8_proxy_r{radius_mm:g}mm_rot{rotation_deg:g}deg_jit{angular_jitter_deg:g}deg_s{seed}",
        ring,
        "assumed geometry; exact UMA-8 v2 mic coordinates unverified",
        "7 physical mics on assumed ring, with optional angular placement error; unpopulated center PDM port omitted",
    )
