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


def uma16_v2_mic_numbered() -> Geometry:
    """Physical MIC1..MIC16 labels, source side up, +x opposite the USB extension.

    Manual page 7, Figure 1. These are physical MIC labels; assigning them to
    identically numbered USB channels remains a separate calibration hypothesis.
    """
    labels = ((8, 7, 10, 9), (6, 5, 12, 11), (4, 3, 14, 13), (2, 1, 16, 15))
    xyz = np.zeros((16, 3))
    for row, microphones in enumerate(labels):
        for column, label in enumerate(microphones):
            xyz[label - 1] = ((1.5 - row) * 0.042, (1.5 - column) * 0.042, 0)
    return Geometry(
        "uma16_v2_physical_mic_labels",
        xyz,
        "manufacturer physical MIC labels; USB correspondence requires calibration",
        "Source side up; +x opposite USB extension, +y left viewed from behind USB; MIC1..16 order",
    )
