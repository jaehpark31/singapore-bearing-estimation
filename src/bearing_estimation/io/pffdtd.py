"""PFFDTD model export: shoebox room and floor-standing boxes as one-sided triangle meshes.

PFFDTD (https://github.com/bsxfun/pffdtd, MIT) reads ``mats_hash`` triangles per material,
``sources`` and ``receivers``. Each triangle's normal (right-hand rule) points into air and
its material is active on that side only (``sides`` = 2), as PFFDTD's voxelizer expects;
material ``"rigid"`` is written as PFFDTD's two-sided rigid ``_RIGID``.
Absorption is written as 11 octave-band Sabine coefficients, 16 Hz to 16 kHz, for PFFDTD's
``fit_to_Sabs_oct_11``.
"""

from __future__ import annotations
import numpy as np

OCTAVES_11_HZ = [16, 31.5, 63, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]
RIGID = "_RIGID"  # PFFDTD's name for unmarked, perfectly rigid triangles (sides = 0)


def octave_absorption(name: str) -> list[float]:
    """pyroomacoustics database coefficients extended to 16 Hz–16 kHz by holding end bands."""
    from pyroomacoustics.parameters import materials_data

    for category in materials_data["absorption"].values():
        if name in category:
            coeffs = category[name]["coeffs"]
            break
    else:
        raise ValueError(f"unknown pyroomacoustics material: {name}")
    bands = materials_data["center_freqs"][: len(coeffs)]
    return [float(np.interp(np.log(f), np.log(bands), coeffs)) for f in OCTAVES_11_HZ]


def _rectangle(origin, u, v):
    (o, u, v) = (np.asarray(origin, float), np.asarray(u, float), np.asarray(v, float))
    corners = [o, o + u, o + u + v, o + v]
    return [(corners[0], corners[1], corners[2]), (corners[0], corners[2], corners[3])]


def room_triangles(room_m):
    """Inward-facing triangles of the six room surfaces, keyed by surface name."""
    (x, y, z) = map(float, room_m)
    return {
        "floor": _rectangle((0, 0, 0), (x, 0, 0), (0, y, 0)),
        "ceiling": _rectangle((0, 0, z), (0, y, 0), (x, 0, 0)),
        "wall_x0": _rectangle((0, 0, 0), (0, y, 0), (0, 0, z)),
        "wall_x1": _rectangle((x, 0, 0), (0, 0, z), (0, y, 0)),
        "wall_y0": _rectangle((0, 0, 0), (0, 0, z), (x, 0, 0)),
        "wall_y1": _rectangle((0, y, 0), (x, 0, 0), (0, 0, z)),
    }


def box_triangles(box):
    """Outward-facing top and side triangles; the base on the floor is omitted."""
    (w, d) = box.half
    h = box.height_m
    local = (
        _rectangle((-w, -d, h), (2 * w, 0, 0), (0, 2 * d, 0))
        + _rectangle((-w, -d, 0), (2 * w, 0, 0), (0, 0, h))
        + _rectangle((-w, d, 0), (0, 0, h), (2 * w, 0, 0))
        + _rectangle((w, -d, 0), (0, 2 * d, 0), (0, 0, h))
        + _rectangle((-w, -d, 0), (0, 0, h), (0, 2 * d, 0))
    )
    return [tuple(box.to_world(np.array(tri))) for tri in local]


def model_json(room_m, surface_materials, boxes, sources_m, receivers_m) -> dict:
    """PFFDTD model dict; ``surface_materials`` maps the six room surface names to materials."""
    groups: dict[str, list] = {}
    for surface, triangles in room_triangles(room_m).items():
        groups.setdefault(surface_materials[surface], []).extend(triangles)
    for box in boxes:
        groups.setdefault(box.material, []).extend(box_triangles(box))
    mats = {}
    for index, (name, triangles) in enumerate(sorted(groups.items())):
        points = np.concatenate([np.asarray(t) for t in triangles]).round(9)
        mats[RIGID if name == "rigid" else name] = dict(
            pts=points.tolist(),
            tris=np.arange(len(points)).reshape(-1, 3).tolist(),
            color=[(37 * index) % 256, (91 * index) % 256, (151 * index) % 256],
            sides=[0 if name == "rigid" else 2] * len(triangles),
        )
    return dict(
        mats_hash=mats,
        sources=[dict(name=f"S{i + 1}", xyz=list(map(float, s))) for i, s in enumerate(sources_m)],
        receivers=[
            dict(name=f"R{i + 1}", xyz=list(map(float, r))) for i, r in enumerate(receivers_m)
        ],
    )
