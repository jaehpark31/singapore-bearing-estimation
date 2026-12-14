"""Finite FDTD domains that stand in for open space above a ground plane.

The domain is a box on the ground (z = 0) whose four sides and top are absorbing (normalized
admittance 1, PFFDTD's first-order absorbing condition). Such a boundary reflects strongly at
grazing incidence, as it is for a distant source, so each open face is placed far enough that
every path reflected by it (or diffracted on the way; those are longer) arrives after the
response ends. The response then holds only open-space paths: direct, ground reflection and
obstacle diffraction/reflection.
"""

from __future__ import annotations
import numpy as np

# Open faces: (axis, +1 for the high side, −1 for the low side).
OPEN_FACES = {
    "wall_x0": (0, -1),
    "wall_x1": (0, 1),
    "wall_y0": (1, -1),
    "wall_y1": (1, 1),
    "ceiling": (2, 1),
}


def open_domain(source, receivers, boxes, window_s, c=343.2, guard_s=0.003, min_margin_m=0.5):
    """Domain for one source and its receivers over the ground.

    Returns ``(low_xy, size_m, duration_s)``: the domain's minimum x/y corner (ground at z = 0),
    its size, and the response length, which is the latest direct arrival plus ``window_s``.
    A face reflection at receiver R from source S has length |S′ − R| (S′ mirrored in the face);
    each face is the nearest one with |S′ − R| ≥ c·(duration + ``guard_s``) for all receivers
    and at least ``min_margin_m`` from every source, receiver and box.
    """
    (source, receivers) = (np.asarray(source, float), np.atleast_2d(np.asarray(receivers, float)))
    corners = [np.c_[box.footprint(), np.full(4, z)] for box in boxes for z in (0.0, box.height_m)]
    points = np.vstack([source, receivers, *corners])
    duration = float(np.max(np.linalg.norm(receivers - source, axis=1)) / c + window_s)
    reach = c * (duration + guard_s)
    (low, high) = (points.min(axis=0), points.max(axis=0))
    bounds = {}
    for name, (axis, sign) in OPEN_FACES.items():
        # |S′ − R|² = (S_a + R_a − 2f)² + d⊥²  ⇒  |S_a + R_a − 2f| ≥ √(reach² − d⊥²).
        others = [k for k in range(3) if k != axis]
        across = np.linalg.norm(receivers[:, others] - source[others], axis=1)
        need = np.sqrt(np.maximum(reach**2 - across**2, 0.0))
        total = source[axis] + receivers[:, axis]
        edge = (high if sign > 0 else low)[axis] + sign * min_margin_m
        face = (total + sign * need) / 2
        bounds[name] = float(max(edge, face.max()) if sign > 0 else min(edge, face.min()))
    low_xy = np.array([bounds["wall_x0"], bounds["wall_y0"]])
    size = np.array(
        [
            bounds["wall_x1"] - bounds["wall_x0"],
            bounds["wall_y1"] - bounds["wall_y0"],
            bounds["ceiling"],
        ]
    )
    return (low_xy, size, duration)
