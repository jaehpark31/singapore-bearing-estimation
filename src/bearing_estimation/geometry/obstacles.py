"""Floor-standing box obstacles in a shoebox room: line of sight, edge routes, wall reflections.

Room metres, +z up, floor z = 0, walls at x = 0/Lx and y = 0/Ly, ceiling z = Lz. A box is a
vertical prism standing on the floor: footprint centre, yaw counterclockwise from room +x,
``width_m`` along its local x, ``depth_m`` along local y and ``height_m``. A thin panel is a
box with a small depth. Geometry is exact (no sampling along segments).

Edge routes are the shortest source→edge→receiver paths around one box: over a top edge or a
vertical edge, or wrapped across one face between two parallel edges (thick boxes). They give
the excess path length that sets diffraction strength; they do not compute an amplitude.
"""

from __future__ import annotations
from dataclasses import dataclass
from itertools import product
import numpy as np

SPEED_OF_SOUND_M_S = 343.0
REFERENCE_HZ = 1000.0
_EPS = 1e-9


@dataclass(frozen=True)
class Box:
    center_xy_m: tuple[float, float]
    yaw_deg: float
    width_m: float
    depth_m: float
    height_m: float
    material: str = "rigid"

    def __post_init__(self):
        if min(self.width_m, self.depth_m, self.height_m) <= 0:
            raise ValueError("box width, depth and height must be positive")

    @property
    def half(self) -> np.ndarray:
        return np.array([self.width_m / 2, self.depth_m / 2])

    def _rotation(self) -> np.ndarray:
        (c, s) = (np.cos(np.deg2rad(self.yaw_deg)), np.sin(np.deg2rad(self.yaw_deg)))
        return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])

    def to_local(self, points) -> np.ndarray:
        offset = np.array([*self.center_xy_m, 0.0])
        return (np.atleast_2d(np.asarray(points, float)) - offset) @ self._rotation()

    def to_world(self, points) -> np.ndarray:
        offset = np.array([*self.center_xy_m, 0.0])
        return np.atleast_2d(np.asarray(points, float)) @ self._rotation().T + offset

    def footprint(self) -> np.ndarray:
        """Counterclockwise world xy corners."""
        (w, d) = self.half
        return self.to_world([[-w, -d, 0], [w, -d, 0], [w, d, 0], [-w, d, 0]])[:, :2]

    def contains(self, point, margin_m: float = 0.0) -> bool:
        p = self.to_local(point)[0]
        (w, d) = self.half + margin_m
        return abs(p[0]) < w and abs(p[1]) < d and p[2] < self.height_m + margin_m

    def blocks(self, a, b) -> bool:
        """Whether segment a→b passes through the box interior (touching a face does not count)."""
        (a, b) = self.to_local([a, b])
        (w, d) = self.half
        low = np.array([-w, -d, 0.0]) + _EPS
        high = np.array([w, d, self.height_m]) - _EPS
        step = b - a
        (t0, t1) = (0.0, 1.0)
        for k in range(3):
            if abs(step[k]) < 1e-15:
                if not low[k] < a[k] < high[k]:
                    return False
                continue
            (u, v) = sorted(((low[k] - a[k]) / step[k], (high[k] - a[k]) / step[k]))
            (t0, t1) = (max(t0, u), min(t1, v))
            if t0 >= t1:
                return False
        return True

    def routes(self):
        """Local (kind, edge start, edge end, face offset) for every single-edge or face wrap."""
        (w, d) = self.half
        h = self.height_m
        top = [((-w, y, h), (w, y, h), (0, -2 * y, 0)) for y in (-d, d)] + [
            ((x, -d, h), (x, d, h), (-2 * x, 0, 0)) for x in (-w, w)
        ]
        corners = [(-w, -d), (w, -d), (w, d), (-w, d)]
        side = []
        for i, (x, y) in enumerate(corners):
            (nx, ny) = corners[(i + 1) % 4]
            for p, q in (((x, y), (nx, ny)), ((nx, ny), (x, y))):
                side.append(((*p, 0), (*p, h), (q[0] - p[0], q[1] - p[1], 0)))
        for kind, edges in (("top", top), ("side", side)):
            for p0, p1, offset in edges:
                yield (kind, np.array(p0, float), np.array(p1, float), np.zeros(3))
                yield (kind, np.array(p0, float), np.array(p1, float), np.array(offset, float))


def wrap_points(source, receiver, p0, p1, offset) -> np.ndarray:
    """Shortest S → line p0p1 → (face of width |offset|) → line p0p1+offset → R.

    Unfolding the two half-planes about the parallel edges into the face plane makes the path
    straight; crossing points are clipped to the finite edge. ``offset = 0`` is a single edge.
    """
    (source, receiver, p0, p1, offset) = map(np.asarray, (source, receiver, p0, p1, offset))
    length = float(np.linalg.norm(p1 - p0))
    unit = (p1 - p0) / length
    q0 = p0 + offset
    (s_source, s_receiver) = (float((source - p0) @ unit), float((receiver - q0) @ unit))
    r_source = float(np.linalg.norm(source - p0 - s_source * unit))
    r_receiver = float(np.linalg.norm(receiver - q0 - s_receiver * unit))
    width = float(np.linalg.norm(offset))
    total = r_source + width + r_receiver
    if total < 1e-12:
        return np.array([source, p0, q0, receiver])
    s1 = np.clip(s_source + (s_receiver - s_source) * r_source / total, 0, length)
    s2 = np.clip(s_source + (s_receiver - s_source) * (r_source + width) / total, 0, length)
    return np.array([source, p0 + s1 * unit, q0 + s2 * unit, receiver])


def polyline_length(points) -> float:
    return float(np.linalg.norm(np.diff(points, axis=0), axis=1).sum())


def azimuth_deg(origin, target) -> float:
    delta = np.asarray(target, float) - np.asarray(origin, float)
    return float(np.degrees(np.arctan2(delta[1], delta[0])) % 360)


def elevation_deg(origin, target) -> float:
    delta = np.asarray(target, float) - np.asarray(origin, float)
    return float(np.degrees(np.arctan2(delta[2], np.hypot(delta[0], delta[1]))))


# Room surfaces as (axis, coordinate index into (0, room size)); open surfaces neither reflect
# nor bound apertures (they stand for free space beyond an absorbing domain boundary).
SURFACE_PLANES = {
    "wall_x0": (0, 0),
    "wall_x1": (0, 1),
    "wall_y0": (1, 0),
    "wall_y1": (1, 1),
    "floor": (2, 0),
    "ceiling": (2, 1),
}


def _wall_clearance(point, room_m, open_surfaces=()) -> float:
    gaps = [
        point[axis] if side == 0 else room_m[axis] - point[axis]
        for name, (axis, side) in SURFACE_PLANES.items()
        if axis < 2 and name not in open_surfaces
    ]
    return float(min(gaps, default=np.inf))


def edge_routes(source, receiver, room_m, boxes, index, min_aperture_m, open_surfaces=()):
    """Valid shortest routes around ``boxes[index]``, sorted by length.

    A route is valid when no segment enters any box and the gap it passes through is at least
    ``min_aperture_m``: ceiling clearance for top edges, horizontal wall clearance for vertical
    edges (open surfaces impose none). ponytail: gaps to other boxes are not measured; the scene
    sampler keeps boxes apart.
    """
    box = boxes[index]
    (s_local, r_local) = box.to_local([source, receiver])
    found = []
    for kind, p0, p1, offset in box.routes():
        points = box.to_world(wrap_points(s_local, r_local, p0, p1, offset))
        edges = points[1:3]
        if (
            kind == "top"
            and "ceiling" not in open_surfaces
            and room_m[2] - box.height_m < min_aperture_m
        ):
            continue
        if (
            kind == "side"
            and min(_wall_clearance(e, room_m, open_surfaces) for e in edges) < min_aperture_m
        ):
            continue
        segments = [(points[0], points[1]), (points[2], points[3])]
        if any(b.blocks(*seg) for seg in segments for b in boxes):
            continue
        if any(b.blocks(points[1], points[2]) for i, b in enumerate(boxes) if i != index):
            continue
        found.append(
            dict(
                box=index,
                kind=kind,
                wrap=bool(np.any(offset)),
                length_m=polyline_length(points),
                arrival_azimuth_deg=azimuth_deg(receiver, points[2]),
                points=points,
            )
        )
    return sorted(found, key=lambda route: route["length_m"])


def wall_reflections(source, receiver, room_m, boxes, max_order: int = 2, open_surfaces=()):
    """Specular wall/floor/ceiling paths up to ``max_order`` that no box obstructs.

    Image-source unfolding of the shoebox without its ``open_surfaces``; each image counts once
    (perpendicular mirrors commute). Reflections from box faces are not included.
    """
    room = np.asarray(room_m, float)
    (source, receiver) = (np.asarray(source, float), np.asarray(receiver, float))
    planes = [
        (axis, (0.0, room[axis])[side])
        for name, (axis, side) in SURFACE_PLANES.items()
        if name not in open_surfaces
    ]
    (paths, seen) = ([], set())
    for order in range(1, max_order + 1):
        for sequence in product(planes, repeat=order):
            if any(sequence[i] == sequence[i + 1] for i in range(order - 1)):
                continue
            image = source.copy()
            for axis, value in sequence:
                image[axis] = 2 * value - image[axis]
            (points, current, target, ok) = ([receiver], receiver, image, True)
            for axis, value in reversed(sequence):
                denominator = target[axis] - current[axis]
                t = (value - current[axis]) / denominator if abs(denominator) > 1e-12 else -1
                hit = current + t * (target - current)
                # Closed interval: a path through a room edge (both planes at once) is valid.
                if not -1e-12 <= t <= 1 + 1e-12 or np.any(hit < -1e-9) or np.any(hit > room + 1e-9):
                    ok = False
                    break
                points.append(hit)
                target = target.copy()
                target[axis] = 2 * value - target[axis]
                current = hit
            key = tuple(np.round(image, 9))
            if not ok or key in seen:
                continue
            points.append(source)
            points = np.array(points[::-1])
            segments = zip(points[:-1], points[1:])
            if any(b.blocks(a, c) for (a, c) in segments for b in boxes):
                continue
            seen.add(key)
            paths.append(
                dict(
                    order=order,
                    planes=[f"{'xyz'[axis]}={value:g}" for axis, value in sequence],
                    length_m=polyline_length(points),
                    arrival_azimuth_deg=azimuth_deg(receiver, points[-2]),
                )
            )
    return sorted(paths, key=lambda path: path["length_m"])


def classify(
    source,
    receiver,
    room_m,
    boxes,
    min_aperture_m: float = 0.2,
    max_order: int = 2,
    open_surfaces=(),
):
    """Path class and labels for one source/receiver point pair.

    ``los``: open line of sight, nearest edge route beyond half a 1 kHz wavelength.
    ``grazing``: open, but an edge route is within half a wavelength (first Fresnel zone).
    ``shadow``: one box blocks the line; a valid edge route around it exists.
    ``reflection_only``: blocked, no edge route, but a wall reflection reaches the receiver.
    ``blocked``: no direct, edge or wall-reflection path (excluded from datasets).
    ``unsupported``: two or more boxes block the line (double diffraction not modelled).
    ``open_surfaces`` neither reflect nor limit apertures (open-space layouts).
    """
    (source, receiver) = (np.asarray(source, float), np.asarray(receiver, float))
    direct = float(np.linalg.norm(receiver - source))
    blockers = [i for i, box in enumerate(boxes) if box.blocks(source, receiver)]
    reflections = wall_reflections(source, receiver, room_m, boxes, max_order, open_surfaces)
    half_wavelength = SPEED_OF_SOUND_M_S / REFERENCE_HZ / 2
    if len(blockers) > 1:
        (path_class, routes) = ("unsupported", [])
    else:
        indices = blockers or range(len(boxes))
        routes = sorted(
            (
                r
                for i in indices
                for r in edge_routes(
                    source, receiver, room_m, boxes, i, min_aperture_m, open_surfaces
                )
            ),
            key=lambda route: route["length_m"],
        )
        if not blockers:
            near = routes and routes[0]["length_m"] - direct < half_wavelength
            path_class = "grazing" if near else "los"
        elif routes:
            path_class = "shadow"
        else:
            path_class = "reflection_only" if reflections else "blocked"
    best = routes[0] if routes else None
    excess = best["length_m"] - direct if best else float("nan")
    first = reflections[0] if reflections else None
    return dict(
        path_class=path_class,
        blocking_boxes=blockers,
        direct_m=direct,
        direct_azimuth_deg=azimuth_deg(receiver, source),
        edge_box=best["box"] if best else -1,
        edge_kind=(best["kind"] + ("_wrap" if best["wrap"] else "")) if best else "",
        edge_length_m=best["length_m"] if best else float("nan"),
        excess_path_m=excess,
        fresnel_number_1khz=2 * excess / (2 * half_wavelength),
        edge_arrival_azimuth_deg=best["arrival_azimuth_deg"] if best else float("nan"),
        edge_arrival_elevation_deg=elevation_deg(receiver, best["points"][2]) if best else float("nan"),
        wall_paths_visible=len(reflections),
        first_wall_path_order=first["order"] if first else 0,
        first_wall_path_length_m=first["length_m"] if first else float("nan"),
        first_wall_path_azimuth_deg=first["arrival_azimuth_deg"] if first else float("nan"),
    )
