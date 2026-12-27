"""Path morphing with point correspondence (original implementation).

The base editor animates shape keys by knot index only
(VectorPaths.kt `withShapeKeys` pads a shorter key with the first
key's knots), so morphing between paths with different point counts,
different start vertices or opposite winding twists badly. This module
adds the missing piece:

* arc-length resampling of both contours to a common point count,
* correspondence search: the cyclic shift (and optional reversal) of
  the target that minimises total squared travel, so the morph takes
  the short way around instead of rotating through itself,
* eased interpolation, optionally along a slight arc (rotation of the
  travel vector) instead of a straight line,
* multi-contour matching by centroid/area with grow-from-centroid for
  contours that appear or disappear.
"""
from __future__ import annotations

import math

from geom import Contour, Knot, Pt, centroid, dist, flatten, lerp_pt, \
    resample, rotate, signed_area, sub


def ease(name: str, t: float) -> float:
    t = min(max(t, 0.0), 1.0)
    if name == "linear":
        return t
    if name == "smooth":            # smoothstep
        return t * t * (3 - 2 * t)
    if name == "ease-in":
        return t * t
    if name == "ease-out":
        return 1 - (1 - t) ** 2
    if name == "ease-in-out":
        return 2 * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 2 / 2
    raise ValueError(f"unknown easing {name!r}")


def best_correspondence(src: list[Pt], dst: list[Pt],
                        closed: bool) -> list[Pt]:
    """Reorder `dst` (same length as `src`) for minimum total travel.

    Closed paths: try every cyclic shift, both windings. Open paths:
    forward or reversed. Cost is sum of squared distances; ties keep
    the earliest candidate so results are deterministic.
    """
    n = len(src)
    if n == 0 or len(dst) != n:
        raise ValueError("correspondence needs equal non-empty point lists")
    if n == 1:
        return list(dst)

    def cost(candidate: list[Pt]) -> float:
        return sum((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2
                   for a, b in zip(src, candidate))

    candidates: list[list[Pt]] = []
    if closed:
        for winding in (dst, list(reversed(dst))):
            for shift in range(n):
                candidates.append(winding[shift:] + winding[:shift])
    else:
        candidates = [list(dst), list(reversed(dst))]
    return min(candidates, key=cost)


def morph_points(src: list[Pt], dst: list[Pt], t: float,
                 easing: str = "smooth", arc: float = 0.0) -> list[Pt]:
    """Interpolate corresponding points. `arc` (radians, signed) bows
    each point's travel path sideways, peaking mid-morph."""
    e = ease(easing, t)
    out = []
    for a, b in zip(src, dst):
        p = lerp_pt(a, b, e)
        if arc:
            # rotate the remaining travel vector; zero at both ends
            bow = math.sin(math.pi * e) * arc
            p = lerp_pt(a, _rotated_target(a, b, bow), e) \
                if e not in (0.0, 1.0) else p
        out.append(p)
    return out


def _rotated_target(a: Pt, b: Pt, angle: float) -> Pt:
    from geom import add
    return add(a, rotate(sub(b, a), angle))


def morph_contour(a: Contour, b: Contour, t: float, count: int = 64,
                  easing: str = "smooth", arc: float = 0.0) -> Contour:
    """Morph one contour into another; result is a polyline contour of
    `count` knots (handles dropped, shape carried by point density)."""
    closed = a.closed and b.closed
    src = resample(a, count)
    dst = best_correspondence(src, resample(b, count), closed)
    pts = morph_points(src, dst, t, easing, arc)
    return Contour([Knot(p) for p in pts], closed=closed,
                   exclude=a.exclude)


def _match_contours(a_list: list[Contour], b_list: list[Contour]):
    """Greedy pairing by centroid distance normalised by size, so a
    small hole pairs with the nearby small hole, not a far big shape.
    Returns (pairs, unmatched_a, unmatched_b)."""
    def key(c: Contour):
        pts = flatten(c)
        return centroid(pts), abs(signed_area(pts))

    a_keys = [key(c) for c in a_list]
    b_keys = [key(c) for c in b_list]

    def cost(i: int, j: int) -> float:
        ca, area_a = a_keys[i]
        cb, area_b = b_keys[j]
        return dist(ca, cb) + 2.0 * abs(math.sqrt(area_a) -
                                        math.sqrt(area_b))

    # Optimal assignment (brute force; contour counts are small).
    # Greedy pairing mis-assigns concentric contours (outer + hole
    # share a centroid), so minimise total cost instead. Unmatched
    # contours pay a flat penalty so a bad pairing loses to grow/shrink.
    n, m = len(a_list), len(b_list)

    def unmatched_a(i: int) -> float:   # shrink-away cost
        return 4.0 * math.sqrt(a_keys[i][1]) + 20.0

    def unmatched_b(j: int) -> float:   # grow-in cost
        return 4.0 * math.sqrt(b_keys[j][1]) + 20.0
    size = max(n, m)
    best_pairs: list[tuple[int, int]] = []
    best_total = float("inf")
    if size <= 8:
        def search(i: int, used: frozenset, total: float,
                   pairs: list[tuple[int, int]]) -> None:
            nonlocal best_pairs, best_total
            if total >= best_total:
                return
            if i == n:
                total += sum(unmatched_b(j) for j in range(m)
                             if j not in used)
                if total < best_total:
                    best_total, best_pairs = total, list(pairs)
                return
            search(i + 1, used, total + unmatched_a(i), pairs)
            for j in range(m):
                if j not in used:
                    search(i + 1, used | {j}, total + cost(i, j),
                           pairs + [(i, j)])
        search(0, frozenset(), 0.0, [])
        pairs = best_pairs
    else:
        scored = sorted((cost(i, j), i, j)
                        for i in range(n) for j in range(m))
        pairs, used_a, used_b = [], set(), set()
        for _, i, j in scored:
            if i not in used_a and j not in used_b:
                pairs.append((i, j))
                used_a.add(i)
                used_b.add(j)
    used_a = {i for i, _ in pairs}
    used_b = {j for _, j in pairs}
    return (pairs,
            [i for i in range(len(a_list)) if i not in used_a],
            [j for j in range(len(b_list)) if j not in used_b])


def morph_shapes(a_list: list[Contour], b_list: list[Contour], t: float,
                 count: int = 64, easing: str = "smooth",
                 arc: float = 0.0) -> list[Contour]:
    """Morph a whole shape (several contours). Contours present on only
    one side shrink into / grow out of their own centroid."""
    e = ease(easing, t)
    pairs, only_a, only_b = _match_contours(a_list, b_list)
    out: list[Contour] = []
    for i, j in pairs:
        out.append(morph_contour(a_list[i], b_list[j], t, count,
                                 easing, arc))
    for i in only_a:      # disappearing: collapse to centroid
        c = a_list[i]
        cen = centroid(flatten(c))
        pts = [lerp_pt(p, cen, e) for p in resample(c, count)]
        out.append(Contour([Knot(p) for p in pts], closed=c.closed,
                           exclude=c.exclude))
    for j in only_b:      # appearing: grow from centroid
        c = b_list[j]
        cen = centroid(flatten(c))
        pts = [lerp_pt(cen, p, e) for p in resample(c, count)]
        out.append(Contour([Knot(p) for p in pts], closed=c.closed,
                           exclude=c.exclude))
    return out


def morph_travel(a: Contour, b: Contour, count: int = 64) -> float:
    """Mean point travel under the chosen correspondence; a quality
    metric for comparing correspondence strategies."""
    src = resample(a, count)
    dst = best_correspondence(src, resample(b, count),
                              a.closed and b.closed)
    return sum(dist(p, q) for p, q in zip(src, dst)) / max(count, 1)
