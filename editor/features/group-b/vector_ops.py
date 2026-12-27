"""Vector path editing operations beyond the base editor (original).

Base (VectorEdit.kt) already has: move point/handle (angle/distance
lock), pull handles, toggle curve, remove point, insert point on a
segment (de Casteljau), append point, hit testing. Missing there and
implemented here:

* node typing: corner / smooth / symmetric conversion,
* simplify: drop knots whose removal moves the outline by at most a
  tolerance (measured on the flattened curve),
* smooth a polyline into Bezier knots (Catmull-Rom -> Bezier),
* reverse, split a closed contour open at a knot, join two open
  contours, split a contour into two at two knots,
* arc length / point-at-length on the true curve, tight bounds,
* align / distribute selected knots, transform contour by affine.
"""
from __future__ import annotations

import math

from geom import Contour, Knot, Pt, add, bounds, cubic, dist, flatten, \
    lerp_pt, length, mul, normalize, point_at_length, polyline_lengths, \
    segment_controls, sub
from rig import Affine, affine_apply


def node_type(knot: Knot) -> str:
    if knot.in_handle is None and knot.out_handle is None:
        return "corner"
    if knot.in_handle is None or knot.out_handle is None:
        return "corner"
    vin = sub(knot.p, knot.in_handle)
    vout = sub(knot.out_handle, knot.p)
    if length(vin) < 1e-9 or length(vout) < 1e-9:
        return "corner"
    cosang = (vin[0] * vout[0] + vin[1] * vout[1]) / \
        (length(vin) * length(vout))
    if cosang < 0.999:
        return "corner"
    return "symmetric" if abs(length(vin) - length(vout)) < 1e-6 \
        else "smooth"


def make_corner(contour: Contour, i: int) -> Contour:
    knots = list(contour.knots)
    knots[i] = Knot(knots[i].p)
    return Contour(knots, contour.closed, contour.exclude)


def make_smooth(contour: Contour, i: int, symmetric: bool = False,
                handle_len: float | None = None) -> Contour:
    """Give knot i collinear handles along the neighbour direction,
    keeping existing handle lengths unless symmetric/handle_len."""
    knots = list(contour.knots)
    n = len(knots)
    k = knots[i]
    prev_p = knots[(i - 1) % n].p if contour.closed or i > 0 else k.p
    next_p = knots[(i + 1) % n].p if contour.closed or i < n - 1 else k.p
    direction = normalize(sub(next_p, prev_p),
                          normalize(sub(next_p, k.p)))
    len_in = handle_len or (dist(k.in_handle, k.p) if k.in_handle
                            else dist(prev_p, k.p) / 3)
    len_out = handle_len or (dist(k.out_handle, k.p) if k.out_handle
                             else dist(next_p, k.p) / 3)
    if symmetric:
        len_in = len_out = (len_in + len_out) / 2
    knots[i] = Knot(k.p, sub(k.p, mul(direction, len_in)),
                    add(k.p, mul(direction, len_out)))
    return Contour(knots, contour.closed, contour.exclude)


def insert_knot(contour: Contour, segment: int, t: float) -> Contour:
    """Shape-preserving insert on a segment (de Casteljau), matching
    base withPointInserted semantics; included so simplify/split can
    rely on it offline."""
    from geom import cubic_split
    n = len(contour.knots)
    if not contour.closed and segment >= n - 1:
        raise ValueError("segment out of range")
    a, b = contour.knots[segment], contour.knots[(segment + 1) % n]
    if a.out_handle is None and b.in_handle is None:
        knots = list(contour.knots)
        knots.insert(segment + 1, Knot(lerp_pt(a.p, b.p, t)))
        return Contour(knots, contour.closed, contour.exclude)
    left, right = cubic_split(*segment_controls(a, b), t)
    knots = list(contour.knots)
    knots[segment] = Knot(a.p, a.in_handle,
                          left[1] if dist(left[1], a.p) > 1e-12 else None)
    bi = (segment + 1) % n
    knots[bi] = Knot(b.p,
                     right[2] if dist(right[2], b.p) > 1e-12 else None,
                     b.out_handle)
    mid = Knot(left[3],
               left[2] if dist(left[2], left[3]) > 1e-12 else None,
               right[1] if dist(right[1], left[3]) > 1e-12 else None)
    knots.insert(n if bi == 0 else bi, mid)
    return Contour(knots, contour.closed, contour.exclude)


def delete_knot(contour: Contour, i: int) -> Contour:
    knots = [k for j, k in enumerate(contour.knots) if j != i]
    return Contour(knots, contour.closed and len(knots) > 2,
                   contour.exclude)


def reverse(contour: Contour) -> Contour:
    knots = [Knot(k.p, k.out_handle, k.in_handle)
             for k in reversed(contour.knots)]
    return Contour(knots, contour.closed, contour.exclude)


def split_open_at(contour: Contour, i: int) -> Contour:
    """Open a closed contour at knot i (that knot becomes both ends'
    anchor: it moves to the front, handles at the cut are dropped)."""
    if not contour.closed:
        return contour
    rotated = contour.knots[i:] + contour.knots[:i]
    knots = [Knot(k.p, k.in_handle, k.out_handle) for k in rotated]
    knots[0] = Knot(knots[0].p, None, knots[0].out_handle)
    knots.append(Knot(knots[0].p, rotated[0].in_handle, None))
    return Contour(knots, False, contour.exclude)


def join(a: Contour, b: Contour, tolerance: float = 1e-6) -> Contour:
    """Join two open contours end to start; reverses b if its end is
    the closer match. Coincident join knots merge into one."""
    if a.closed or b.closed:
        raise ValueError("only open contours can join")
    if not a.knots or not b.knots:
        raise ValueError("empty contour")
    end = a.knots[-1].p
    if dist(end, b.knots[-1].p) < dist(end, b.knots[0].p):
        b = reverse(b)
    knots = list(a.knots)
    start = b.knots[0]
    if dist(end, start.p) <= tolerance:
        merged = Knot(end, a.knots[-1].in_handle, start.out_handle)
        knots = knots[:-1] + [merged] + list(b.knots[1:])
    else:
        knots = knots + list(b.knots)
    return Contour(knots, False, a.exclude)


def close_contour(contour: Contour) -> Contour:
    knots = list(contour.knots)
    if len(knots) > 1 and dist(knots[0].p, knots[-1].p) < 1e-9:
        merged = Knot(knots[0].p, knots[-1].in_handle,
                      knots[0].out_handle)
        knots = [merged] + knots[1:-1]
    return Contour(knots, True, contour.exclude)


def _deviation(original: Contour, simplified: Contour) -> float:
    """Max distance from original outline samples to simplified
    outline (sampled)."""
    simp_pts = flatten(simplified, 32)
    if not simp_pts:
        return float("inf")
    worst = 0.0
    for p in flatten(original, 32):
        # distance to simplified polyline segments
        best = float("inf")
        m = len(simp_pts)
        edges = m if simplified.closed else m - 1
        for i in range(max(edges, 1)):
            a, b = simp_pts[i % m], simp_pts[(i + 1) % m]
            ab = sub(b, a)
            denom = ab[0] ** 2 + ab[1] ** 2
            t = 0.0 if denom < 1e-12 else min(
                max(((p[0] - a[0]) * ab[0] + (p[1] - a[1]) * ab[1])
                    / denom, 0.0), 1.0)
            best = min(best, dist(p, add(a, mul(ab, t))))
        worst = max(worst, best)
    return worst


def simplify(contour: Contour, tolerance: float) -> Contour:
    """Greedily remove the knot whose removal deviates least, while
    deviation stays within tolerance. Endpoints of open contours and
    a minimum of 3 knots (closed) / 2 (open) are kept."""
    current = contour
    minimum = 3 if contour.closed else 2
    while len(current.knots) > minimum:
        best_i, best_dev = None, float("inf")
        n = len(current.knots)
        for i in range(n):
            if not current.closed and i in (0, n - 1):
                continue
            dev = _deviation(current, delete_knot(current, i))
            if dev < best_dev:
                best_i, best_dev = i, dev
        if best_i is None or best_dev > tolerance:
            break
        current = delete_knot(current, best_i)
    return current


def smooth_polyline(points: list[Pt], closed: bool = False,
                    tension: float = 1.0) -> Contour:
    """Catmull-Rom spline through points, as Bezier knots.
    tension 1 = standard Catmull-Rom, 0 = straight handles (corner)."""
    n = len(points)
    knots = []
    for i, p in enumerate(points):
        if not closed and i in (0, n - 1):
            knots.append(Knot(p))
            continue
        prev_p = points[(i - 1) % n]
        next_p = points[(i + 1) % n]
        tangent = mul(sub(next_p, prev_p), tension / 6.0)
        knots.append(Knot(p, sub(p, tangent), add(p, tangent)))
    return Contour(knots, closed)


def arc_length(contour: Contour) -> float:
    pts = flatten(contour, 48)
    return polyline_lengths(pts, contour.closed)[1]


def point_at(contour: Contour, s: float) -> Pt:
    return point_at_length(flatten(contour, 48), contour.closed, s)


def tight_bounds(contour: Contour) -> tuple[Pt, Pt]:
    """Bounds including curve extrema (sampled densely, then refined
    by checking derivative roots per segment)."""
    pts = flatten(contour, 64)
    for _, a, b in contour.segments():
        if a.out_handle is None and b.in_handle is None:
            continue
        c = segment_controls(a, b)
        for axis in (0, 1):
            # derivative of cubic is quadratic: A t^2 + B t + C
            p0, p1, p2, p3 = (c[k][axis] for k in range(4))
            A = -p0 + 3 * p1 - 3 * p2 + p3
            B = 2 * (p0 - 2 * p1 + p2)
            C = -p0 + p1
            roots = []
            if abs(A) < 1e-12:
                if abs(B) > 1e-12:
                    roots = [-C / B]
            else:
                disc = B * B - 4 * A * C
                if disc >= 0:
                    roots = [(-B + math.sqrt(disc)) / (2 * A),
                             (-B - math.sqrt(disc)) / (2 * A)]
            for t in roots:
                if 0 < t < 1:
                    pts.append(cubic(*c, t))
    return bounds(pts)


def transform(contour: Contour, m: Affine) -> Contour:
    def tf(p: Pt | None) -> Pt | None:
        return affine_apply(m, p) if p else None
    return Contour([Knot(affine_apply(m, k.p), tf(k.in_handle),
                         tf(k.out_handle)) for k in contour.knots],
                   contour.closed, contour.exclude)


def align_knots(contour: Contour, indices: list[int], mode: str
                ) -> Contour:
    """Align selected anchors: left/right/top/bottom/center-x/center-y
    (to the selection's extreme or mean). Handles move with anchors."""
    if not indices:
        return contour
    pts = [contour.knots[i].p for i in indices]
    lo, hi = bounds(pts)
    target = {
        "left": (0, lo[0]), "right": (0, hi[0]),
        "top": (1, lo[1]), "bottom": (1, hi[1]),
        "center-x": (0, sum(p[0] for p in pts) / len(pts)),
        "center-y": (1, sum(p[1] for p in pts) / len(pts)),
    }[mode]
    axis, value = target
    knots = list(contour.knots)
    for i in indices:
        p = list(knots[i].p)
        delta = [0.0, 0.0]
        delta[axis] = value - p[axis]
        knots[i] = knots[i].moved_by((delta[0], delta[1]))
    return Contour(knots, contour.closed, contour.exclude)


def distribute_knots(contour: Contour, indices: list[int], axis: int
                     ) -> Contour:
    """Space selected anchors evenly along axis between the extremes."""
    if len(indices) < 3:
        return contour
    ordered = sorted(indices, key=lambda i: contour.knots[i].p[axis])
    first = contour.knots[ordered[0]].p[axis]
    last = contour.knots[ordered[-1]].p[axis]
    knots = list(contour.knots)
    for rank, i in enumerate(ordered):
        want = first + (last - first) * rank / (len(ordered) - 1)
        delta = [0.0, 0.0]
        delta[axis] = want - knots[i].p[axis]
        knots[i] = knots[i].moved_by((delta[0], delta[1]))
    return Contour(knots, contour.closed, contour.exclude)
