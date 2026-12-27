"""Shared 2D geometry for True Motion group-B features (original code).

Mirrors the AbsentMotion 5.7.1 base model (Pt / Knot / Contour in
shared/kotlin/app/absentmotion/model/VectorPaths.kt) so the reference
implementation and the host patch speak the same shapes:
a knot is an anchor point plus optional absolute in/out Bezier handles,
a contour is a list of knots, open or closed.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

Pt = tuple[float, float]

ZERO: Pt = (0.0, 0.0)


def add(a: Pt, b: Pt) -> Pt:
    return (a[0] + b[0], a[1] + b[1])


def sub(a: Pt, b: Pt) -> Pt:
    return (a[0] - b[0], a[1] - b[1])


def mul(a: Pt, k: float) -> Pt:
    return (a[0] * k, a[1] * k)


def dot(a: Pt, b: Pt) -> float:
    return a[0] * b[0] + a[1] * b[1]


def cross(a: Pt, b: Pt) -> float:
    return a[0] * b[1] - a[1] * b[0]


def length(a: Pt) -> float:
    return math.hypot(a[0], a[1])


def dist(a: Pt, b: Pt) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def lerp_pt(a: Pt, b: Pt, t: float) -> Pt:
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def normalize(a: Pt, fallback: Pt = (1.0, 0.0)) -> Pt:
    n = length(a)
    return fallback if n < 1e-12 else (a[0] / n, a[1] / n)


def rotate(a: Pt, angle: float) -> Pt:
    c, s = math.cos(angle), math.sin(angle)
    return (a[0] * c - a[1] * s, a[0] * s + a[1] * c)


@dataclass
class Knot:
    p: Pt
    in_handle: Pt | None = None
    out_handle: Pt | None = None

    @property
    def sharp(self) -> bool:
        return self.in_handle is None and self.out_handle is None

    def moved_by(self, d: Pt) -> "Knot":
        return Knot(add(self.p, d),
                    add(self.in_handle, d) if self.in_handle else None,
                    add(self.out_handle, d) if self.out_handle else None)


@dataclass
class Contour:
    knots: list[Knot] = field(default_factory=list)
    closed: bool = False
    exclude: bool = False

    def segments(self):
        """Yield (index, a_knot, b_knot) for each drawn segment."""
        n = len(self.knots)
        count = n if self.closed else n - 1
        for i in range(max(count, 0)):
            yield i, self.knots[i], self.knots[(i + 1) % n]


def segment_controls(a: Knot, b: Knot) -> tuple[Pt, Pt, Pt, Pt]:
    return a.p, a.out_handle or a.p, b.in_handle or b.p, b.p


def cubic(p0: Pt, p1: Pt, p2: Pt, p3: Pt, t: float) -> Pt:
    u = 1.0 - t
    return add(add(mul(p0, u ** 3), mul(p1, 3 * u * u * t)),
               add(mul(p2, 3 * u * t * t), mul(p3, t ** 3)))


def cubic_split(p0: Pt, p1: Pt, p2: Pt, p3: Pt, t: float):
    """de Casteljau split; returns (left 4 controls, right 4 controls)."""
    ab, bc, cd = lerp_pt(p0, p1, t), lerp_pt(p1, p2, t), lerp_pt(p2, p3, t)
    abc, bcd = lerp_pt(ab, bc, t), lerp_pt(bc, cd, t)
    mid = lerp_pt(abc, bcd, t)
    return (p0, ab, abc, mid), (mid, bcd, cd, p3)


def flatten(contour: Contour, steps_per_segment: int = 24) -> list[Pt]:
    """Polyline approximation. Closed contours do not repeat the start."""
    if not contour.knots:
        return []
    pts: list[Pt] = [contour.knots[0].p]
    for _, a, b in contour.segments():
        if a.out_handle is None and b.in_handle is None:
            pts.append(b.p)
        else:
            c = segment_controls(a, b)
            for k in range(1, steps_per_segment + 1):
                pts.append(cubic(*c, k / steps_per_segment))
    if contour.closed and len(pts) > 1 and dist(pts[0], pts[-1]) < 1e-9:
        pts.pop()
    return pts


def polyline_lengths(pts: list[Pt], closed: bool) -> tuple[list[float], float]:
    """Cumulative arc length at each point, plus total length."""
    cum = [0.0]
    n = len(pts)
    edges = n if closed else n - 1
    for i in range(max(edges, 0)):
        cum.append(cum[-1] + dist(pts[i % n], pts[(i + 1) % n]))
    return cum, cum[-1]


def point_at_length(pts: list[Pt], closed: bool, s: float) -> Pt:
    if not pts:
        return ZERO
    if len(pts) == 1:
        return pts[0]
    cum, total = polyline_lengths(pts, closed)
    if total < 1e-12:
        return pts[0]
    s = s % total if closed else min(max(s, 0.0), total)
    # binary search for the edge containing s
    lo, hi = 0, len(cum) - 1
    while lo < hi - 1:
        mid = (lo + hi) // 2
        if cum[mid] <= s:
            lo = mid
        else:
            hi = mid
    seg = cum[lo + 1] - cum[lo]
    t = 0.0 if seg < 1e-12 else (s - cum[lo]) / seg
    return lerp_pt(pts[lo % len(pts)], pts[(lo + 1) % len(pts)], t)


def resample(contour: Contour, count: int) -> list[Pt]:
    """`count` points spaced evenly by arc length along the contour.

    Closed contours wrap (no duplicated seam point); open contours
    include both endpoints.
    """
    if count <= 0:
        return []
    pts = flatten(contour)
    if not pts:
        return []
    if len(pts) == 1 or count == 1:
        return [pts[0]] * count
    _, total = polyline_lengths(pts, contour.closed)
    if total < 1e-12:
        return [pts[0]] * count
    if contour.closed:
        return [point_at_length(pts, True, total * i / count)
                for i in range(count)]
    return [point_at_length(pts, False, total * i / (count - 1))
            for i in range(count)]


def signed_area(pts: list[Pt]) -> float:
    s = 0.0
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        s += a[0] * b[1] - b[0] * a[1]
    return s / 2.0


def centroid(pts: list[Pt]) -> Pt:
    if not pts:
        return ZERO
    return (sum(p[0] for p in pts) / len(pts),
            sum(p[1] for p in pts) / len(pts))


def bounds(pts: list[Pt]) -> tuple[Pt, Pt]:
    if not pts:
        return ZERO, ZERO
    return ((min(p[0] for p in pts), min(p[1] for p in pts)),
            (max(p[0] for p in pts), max(p[1] for p in pts)))
